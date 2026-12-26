"""Strict SELECT-only SQL guard for the DinePulse AI Text-to-SQL assistant.

Provides defense-in-depth alongside Snowflake's DINEPULSE_AI_READONLY_ROLE:
1. Lexes SQL while respecting single-quoted strings, double-quoted identifiers,
   dollar-quoted strings ($$ ... $$), `--` line comments, and `/* ... */` blocks.
2. Rejects empty queries and stacked/multi-statement queries (`;`).
3. Requires the first significant keyword to be `SELECT` or `WITH`.
4. Blocks DDL, DML, DCL, stage/file commands, session mutations, locking clauses,
   and dangerous Snowflake system functions (`SYSTEM$*`, `GET_DDL`, etc.).
5. Rejects `SELECT ... INTO` patterns.
6. Optionally enforces an allowlist of qualified table names.
7. Enforces a safe `LIMIT` cap when none (or a larger one) is specified.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

FORBIDDEN_KEYWORDS: frozenset[str] = frozenset(
    {
        "INSERT",
        "UPDATE",
        "DELETE",
        "MERGE",
        "UPSERT",
        "DROP",
        "ALTER",
        "CREATE",
        "TRUNCATE",
        "RENAME",
        "GRANT",
        "REVOKE",
        "COPY",
        "PUT",
        "GET",
        "REMOVE",
        "RM",
        "LIST",
        "LS",
        "CALL",
        "EXEC",
        "EXECUTE",
        "DECLARE",
        "BEGIN",
        "COMMIT",
        "ROLLBACK",
        "SAVEPOINT",
        "USE",
        "SET",
        "UNSET",
        "SHOW",
        "DESCRIBE",
        "EXPLAIN",
        "COMMENT",
        "UNDROP",
        "ATTACH",
        "DETACH",
        "LOAD",
        "INTO",
        "LOCK",
        "UNLOCK",
        "VACUUM",
        "REINDEX",
        "PRAGMA",
    }
)

FORBIDDEN_FUNCTION_PREFIXES: tuple[str, ...] = (
    "SYSTEM$",
    "PG_",
    "UTL_",
)

FORBIDDEN_FUNCTIONS: frozenset[str] = frozenset(
    {
        "GET_DDL",
        "CURRENT_SESSION",
        "LOAD_FILE",
        "READ_FILE",
        "RESULT_SCAN",
    }
)

DEFAULT_ALLOWED_TABLES: frozenset[str] = frozenset(
    {
        "GOLD.MART_CITY_DAILY_KPIS",
        "GOLD.MART_RESTAURANT_PERFORMANCE",
        "GOLD.MART_CUSTOMER_RFM",
        "GOLD.MART_REVIEW_INSIGHTS",
        "SILVER.DIM_CITIES",
        "SILVER.DIM_CUSTOMERS",
        "SILVER.DIM_RESTAURANTS",
        "SILVER.DIM_MENU_ITEMS",
        "SILVER.DIM_DELIVERY_PARTNERS",
        "SILVER.FCT_ORDERS",
        "SILVER.FCT_REVIEWS",
        "SILVER.REVIEW_ENRICHMENTS",
        "DINEPULSE_DB.GOLD.MART_CITY_DAILY_KPIS",
        "DINEPULSE_DB.GOLD.MART_RESTAURANT_PERFORMANCE",
        "DINEPULSE_DB.GOLD.MART_CUSTOMER_RFM",
        "DINEPULSE_DB.GOLD.MART_REVIEW_INSIGHTS",
        "DINEPULSE_DB.SILVER.DIM_CITIES",
        "DINEPULSE_DB.SILVER.DIM_CUSTOMERS",
        "DINEPULSE_DB.SILVER.DIM_RESTAURANTS",
        "DINEPULSE_DB.SILVER.DIM_MENU_ITEMS",
        "DINEPULSE_DB.SILVER.DIM_DELIVERY_PARTNERS",
        "DINEPULSE_DB.SILVER.FCT_ORDERS",
        "DINEPULSE_DB.SILVER.FCT_REVIEWS",
        "DINEPULSE_DB.SILVER.REVIEW_ENRICHMENTS",
    }
)


class SQLSecurityError(ValueError):
    """Raised when a SQL statement fails SELECT-only guardrail checks."""


@dataclass(frozen=True)
class GuardedSQLResult:
    sanitized_sql: str
    was_limit_applied: bool
    detected_limit: int | None


def _strip_comments_and_strings(sql: str) -> tuple[str, int]:
    """Return SQL with comments and literal contents neutralized, plus semicolon count."""
    out: list[str] = []
    i = 0
    n = len(sql)
    semicolons = 0

    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""

        # Line comment: -- ...
        if ch == "-" and nxt == "-":
            while i < n and sql[i] != "\n":
                i += 1
            out.append(" ")
            continue

        # Block comment: /* ... */
        if ch == "/" and nxt == "*":
            end = sql.find("*/", i + 2)
            if end == -1:
                raise SQLSecurityError("Unterminated block comment detected.")
            i = end + 2
            out.append(" ")
            continue

        # Single-quoted string literal (handles '' escapes)
        if ch == "'":
            i += 1
            closed = False
            while i < n:
                if sql[i] == "'":
                    if i + 1 < n and sql[i + 1] == "'":
                        i += 2
                        continue
                    i += 1
                    closed = True
                    break
                i += 1
            if not closed:
                raise SQLSecurityError("Unterminated single-quoted string literal detected.")
            out.append(" __STR__ ")
            continue

        # Dollar-quoted string literal: $$ ... $$
        if ch == "$" and nxt == "$":
            end = sql.find("$$", i + 2)
            if end == -1:
                raise SQLSecurityError("Unterminated dollar-quoted string literal detected.")
            i = end + 2
            out.append(" __STR__ ")
            continue

        # Double-quoted identifier (preserve identifier name uppercased? replace with space token to avoid hiding keywords)
        if ch == '"':
            i += 1
            ident: list[str] = []
            closed = False
            while i < n:
                if sql[i] == '"':
                    if i + 1 < n and sql[i + 1] == '"':
                        ident.append('"')
                        i += 2
                        continue
                    i += 1
                    closed = True
                    break
                ident.append(sql[i])
                i += 1
            if not closed:
                raise SQLSecurityError("Unterminated double-quoted identifier detected.")
            out.append(f' "{"".join(ident)}" ')
            continue

        if ch == ";":
            semicolons += 1

        out.append(ch)
        i += 1

    return "".join(out), semicolons


def _strip_single_trailing_semicolon(sql: str) -> str:
    """Remove at most one trailing semicolon outside comments/whitespace."""
    stripped = sql.strip()
    if stripped.endswith(";"):
        return stripped[:-1].rstrip()
    return stripped


def _extract_limit(cleaned_sql: str) -> int | None:
    """Find a top-level trailing LIMIT <int> clause if present."""
    match = re.search(r"\bLIMIT\s+(\d+)\s*$", cleaned_sql, flags=re.IGNORECASE)
    if match:
        return int(match.group(1))
    return None


def _extract_table_refs(cleaned_sql: str) -> list[str]:
    """Extract schema/table references appearing after FROM or JOIN clauses."""
    refs: list[str] = []
    # Match optional db.schema.table or schema.table or table (ignoring CTE/subquery parens)
    pattern = re.compile(
        r"\b(?:FROM|JOIN)\s+(?!\()([A-Za-z_][A-Za-z0-9_$]*(?:\.[A-Za-z_][A-Za-z0-9_$]*){0,2})",
        flags=re.IGNORECASE,
    )
    for match in pattern.finditer(cleaned_sql):
        refs.append(match.group(1).upper())
    return refs


def _extract_cte_names(cleaned_sql: str) -> set[str]:
    """Extract CTE aliases declared in a leading WITH clause."""
    ctes: set[str] = set()
    if not re.match(r"^\s*WITH\b", cleaned_sql, flags=re.IGNORECASE):
        return ctes
    for match in re.finditer(r"(?:\bWITH|,)\s*(?:RECURSIVE\s+)?([A-Za-z_][A-Za-z0-9_]*)\s+AS\s*\(", cleaned_sql, flags=re.IGNORECASE):
        ctes.add(match.group(1).upper())
    return ctes


def validate_select_only(
    sql: str,
    *,
    max_rows: int = 500,
    allowed_tables: frozenset[str] | None = None,
) -> GuardedSQLResult:
    """Validate SQL is strictly a single read-only SELECT/WITH statement.

    Raises SQLSecurityError on any violation.
    """
    if not sql or not sql.strip():
        raise SQLSecurityError("Query cannot be empty.")

    without_trailing = _strip_single_trailing_semicolon(sql)
    cleaned, semicolons = _strip_comments_and_strings(without_trailing)

    if semicolons > 0:
        raise SQLSecurityError("Multiple SQL statements (stacked queries) are not allowed.")

    if not cleaned.strip():
        raise SQLSecurityError("Query contains only comments or whitespace.")

    # Extract word tokens (including $ for Snowflake SYSTEM$ functions)
    tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_$]*", cleaned)
    if not tokens:
        raise SQLSecurityError("Query does not contain valid SQL tokens.")

    first_token = tokens[0].upper()
    if first_token not in {"SELECT", "WITH"}:
        raise SQLSecurityError(
            f"Only SELECT or WITH queries are permitted; got '{first_token}'."
        )

    # Reject any forbidden keyword appearing anywhere as an unquoted SQL keyword
    upper_tokens = [tok.upper() for tok in tokens]
    for tok in upper_tokens:
        if tok in FORBIDDEN_KEYWORDS:
            raise SQLSecurityError(f"Forbidden SQL keyword detected: '{tok}'.")
        if tok in FORBIDDEN_FUNCTIONS:
            raise SQLSecurityError(f"Forbidden SQL function detected: '{tok}'.")
        if any(tok.startswith(prefix) for prefix in FORBIDDEN_FUNCTION_PREFIXES):
            raise SQLSecurityError(f"Forbidden system function detected: '{tok}'.")

    # Block SELECT ... FOR UPDATE / FOR SHARE
    if re.search(r"\bFOR\s+(?:UPDATE|SHARE)\b", cleaned, flags=re.IGNORECASE):
        raise SQLSecurityError("Row-locking clauses (FOR UPDATE / FOR SHARE) are not allowed.")

    # Block REPLACE INTO while still allowing the scalar REPLACE(str, a, b) function
    if re.search(r"\bREPLACE\s+INTO\b", cleaned, flags=re.IGNORECASE):
        raise SQLSecurityError("Forbidden SQL keyword detected: 'REPLACE INTO'.")

    # Block external stage syntax (`@stage_name`)
    if "@" in cleaned:
        raise SQLSecurityError("External/internal stage references ('@') are not allowed.")

    # Optional table allowlist enforcement (supports CTE names automatically)
    if allowed_tables is not None:
        normalized_allow = {t.upper() for t in allowed_tables}
        short_names = {t.split(".")[-1] for t in normalized_allow}
        ctes = _extract_cte_names(cleaned)
        for ref in _extract_table_refs(cleaned):
            if ref in ctes:
                continue
            if ref not in normalized_allow and ref not in short_names:
                raise SQLSecurityError(
                    f"Table '{ref}' is not in the authorized read-only analytics allowlist."
                )

    # Enforce row limit cap
    detected_limit = _extract_limit(cleaned)
    was_limit_applied = False
    sanitized = without_trailing

    if max_rows > 0:
        if detected_limit is None:
            sanitized = f"{without_trailing}\nLIMIT {max_rows}"
            was_limit_applied = True
            detected_limit = max_rows
        elif detected_limit > max_rows:
            sanitized = re.sub(
                r"\bLIMIT\s+\d+\s*$",
                f"LIMIT {max_rows}",
                without_trailing,
                flags=re.IGNORECASE,
            )
            was_limit_applied = True
            detected_limit = max_rows

    return GuardedSQLResult(
        sanitized_sql=sanitized,
        was_limit_applied=was_limit_applied,
        detected_limit=detected_limit,
    )
