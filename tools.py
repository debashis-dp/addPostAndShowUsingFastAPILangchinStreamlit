from langchain.tools import tool
from typing import Optional
from database import getConnection
import json
import os
from datetime import date
from io import BytesIO

import requests
from openpyxl import load_workbook

@tool
def create_user(
    user_name: Optional[str] = None,
    name: Optional[str] = None,
    password: Optional[str] = None,
    businesstype: Optional[str] = None,
    city: Optional[str] = None,
) -> str:
    """Create a new user record when the user asks to add or create a user.

    Pass any details the user provided and leave unknown fields empty. For
    example, if the user says "add a new user Sourav", treat Sourav as the
    person's name and call this tool with name="Sourav". This tool validates
    required fields and checks that user_name is not already in use. If it is
    taken, do not create a duplicate; show the result to the user. For missing
    fields, show the validation response and ask the user to provide them. Do
    not invent values. The entrydate is set automatically to the current date.
    """
    fields = {
        "user_name": user_name,
        "name": name,
        "password": password,
        "businesstype": businesstype,
        "city": city,
    }
    missing_fields = [
        field for field, value in fields.items()
        if value is None or not value.strip()
    ]
    if missing_fields:
        return f"Missing required field(s): {', '.join(missing_fields)}."

    con = cursor = None
    try:
        con,cursor = getConnection()
        cursor.execute(
            "SELECT user_code FROM dbo.tblUserMaster WHERE user_name = ?",
            user_name.strip(),
        )
        if cursor.fetchone():
            return f"Username '{user_name.strip()}' already exists. No user was created."

        today = date.today()
        entrydate = f"{today.year}-{today.month}-{today.day}"

        cursor.execute(
            """
            INSERT INTO dbo.tblUserMaster
                (user_name, name, password, businesstype, city, entrydate)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            user_name.strip(),
            name.strip(),
            password,
            businesstype.strip(),
            city.strip(),
            entrydate,
        )
        con.commit()
        return f"User '{user_name}' created."
    except Exception as exc:
        if con:
            con.rollback()
        return f"Could not create user: {exc}"
    finally:
        if cursor:
            cursor.close()
        if con:
            con.close()


def create_users_from_excel(file_content: bytes) -> str:
    """Create user records from an Excel workbook.

    The active worksheet must contain user_name, name, password, businesstype,
    and city columns. Validate all non-empty data rows before writing any of
    them, so a missing value prevents a partial import.
    """
    required_columns = ("user_name", "name", "password", "businesstype", "city")
    con = cursor = workbook = None
    try:
        workbook = load_workbook(BytesIO(file_content), read_only=True, data_only=True)
        worksheet = workbook.active
        rows = worksheet.iter_rows(values_only=True)
        headers = next(rows, None)
        if not headers:
            return "The Excel worksheet is empty."

        header_aliases = {"business_type": "businesstype"}
        column_indexes = {}
        for index, header in enumerate(headers):
            if header is None or not str(header).strip():
                continue
            normalized_header = str(header).strip().lower().replace(" ", "_")
            normalized_header = header_aliases.get(normalized_header, normalized_header)
            column_indexes[normalized_header] = index
        missing_columns = [column for column in required_columns if column not in column_indexes]
        if missing_columns:
            return f"Missing required Excel column(s): {', '.join(missing_columns)}."

        users = []
        user_row_numbers = []
        invalid_rows = []
        for row_number, row in enumerate(rows, start=2):
            values = {
                column: row[column_indexes[column]] if column_indexes[column] < len(row) else None
                for column in required_columns
            }
            if all(value is None or not str(value).strip() for value in values.values()):
                continue

            missing_values = [
                column for column, value in values.items()
                if value is None or not str(value).strip()
            ]
            if missing_values:
                invalid_rows.append(f"row {row_number}: {', '.join(missing_values)}")
                continue

            users.append(tuple(str(values[column]).strip() for column in required_columns))
            user_row_numbers.append(row_number)

        if invalid_rows:
            return "Missing required values in " + "; ".join(invalid_rows) + ". No users were created."
        if not users:
            return "No user data rows were found in the Excel worksheet."

        username_rows = {}
        for row_number, user_values in zip(user_row_numbers, users):
            username_rows.setdefault(user_values[0].casefold(), []).append(
                (user_values[0], row_number)
            )
        duplicate_file_usernames = [
            entries for entries in username_rows.values() if len(entries) > 1
        ]
        if duplicate_file_usernames:
            duplicates = "; ".join(
                f"'{entries[0][0]}' in rows {', '.join(str(row) for _, row in entries)}"
                for entries in duplicate_file_usernames
            )
            return f"Duplicate username(s) in Excel: {duplicates}. No users were created."

        today = date.today()
        entrydate = f"{today.year}-{today.month}-{today.day}"
        insert_rows = [(*user_values, entrydate) for user_values in users]

        con, cursor = getConnection()
        existing_usernames = set()
        usernames = [user_values[0] for user_values in users]
        for start in range(0, len(usernames), 1000):
            username_chunk = usernames[start:start + 1000]
            placeholders = ", ".join("?" for _ in username_chunk)
            cursor.execute(
                f"SELECT user_name FROM dbo.tblUserMaster WHERE user_name IN ({placeholders})",
                *username_chunk,
            )
            existing_usernames.update(
                str(row[0]).casefold() for row in cursor.fetchall()
            )

        already_exists = [
            username for username in usernames
            if username.casefold() in existing_usernames
        ]
        if already_exists:
            duplicates = ", ".join(f"'{username}'" for username in already_exists)
            return f"Username(s) already exist: {duplicates}. No users were created."

        cursor.executemany(
            """
            INSERT INTO dbo.tblUserMaster
                (user_name, name, password, businesstype, city, entrydate)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            insert_rows,
        )
        con.commit()
        return f"Created {len(insert_rows)} user(s) from the Excel file."
    except Exception as exc:
        if con:
            con.rollback()
        return f"Could not import users from Excel: {exc}"
    finally:
        if cursor:
            cursor.close()
        if con:
            con.close()
        if workbook:
            workbook.close()


@tool
def update_user(
    user_name: str,
    new_user_name: Optional[str] = None,
    password: Optional[str] = None,
    businesstype: Optional[str] = None,
    city: Optional[str] = None,
) -> str:
    """Update a user by current username. Only supplied fields are changed."""
    if not user_name.strip():
        return "A username is required to identify the user."

    updates = {
        "user_name": new_user_name.strip() if new_user_name is not None else None,
        "password": password,
        "businesstype": businesstype.strip() if businesstype is not None else None,
        "city": city.strip() if city is not None else None,
    }
    updates = {key: value for key, value in updates.items() if value is not None}

    if not updates or any(value == "" for value in updates.values()):
        return "Provide at least one non-empty field to update."

    con = cursor = None
    try:
        con,cursor = getConnection()

        assignments = ", ".join(f"{column} = ?" for column in updates)
        cursor.execute(
            f"UPDATE dbo.tblUserMaster SET {assignments} WHERE user_name = ?",
            *updates.values(),
            user_name.strip(),
        )

        if not cursor.rowcount:
            con.rollback()
            return f"User '{user_name}' was not found."

        con.commit()
        return f"User '{user_name}' updated."
    except Exception:
        if con:
            con.rollback()
        return "Could not update user. Check the database connection and table schema."
    finally:
        if cursor:
            cursor.close()
        if con:
            con.close()


@tool
def delete_user(user_name: str) -> str:
    """Delete a user by an exact username or full name, only on explicit request.

    Search both user_name and name. Delete only when exactly one record matches.
    If multiple records match, report the matching names and usernames and ask
    the user to identify the intended account by username. Never guess.
    """
    user_identifier = user_name.strip()
    if not user_identifier:
        return "A user's name or username is required."

    con = cursor = None
    try:
        con, cursor = getConnection()
        cursor.execute(
            """
            SELECT user_code, user_name, name
            FROM dbo.tblUserMaster
            WHERE user_name = ? OR name = ?
            """,
            user_identifier,
            user_identifier,
        )
        matches = cursor.fetchall()

        if not matches:
            return f"No user matched '{user_identifier}'."
        if len(matches) > 1:
            options = "; ".join(
                f"name='{row[2]}', user_name='{row[1]}'" for row in matches
            )
            return (
                f"More than one user matched '{user_identifier}': {options}. "
                "Please specify the exact username."
            )

        user_code, matched_user_name, matched_name = matches[0]
        cursor.execute(
            "DELETE FROM dbo.tblUserMaster WHERE user_code = ?",
            user_code,
        )
        if not cursor.rowcount:
            con.rollback()
            return f"User '{user_identifier}' was not deleted; the record may have changed."

        con.commit()
        return f"User '{matched_name}' (username '{matched_user_name}') deleted."
    except Exception:
        if con:
            con.rollback()
        return "Could not delete user. Check the database connection and table schema."
    finally:
        if cursor:
            cursor.close()
        if con:
            con.close()


@tool
def get_users(user_name: Optional[str] = None) -> str:
    """Get a user by exact username, or list all users if username is omitted."""
    con = cursor = None
    try:
        con,cursor = getConnection()
        
        columns = "user_code, user_name, businesstype, city"
        if user_name and user_name.strip():
            cursor.execute(
                f"SELECT {columns} FROM dbo.tblUserMaster WHERE user_name = ?",
                user_name.strip(),
            )
        else:
            cursor.execute(
                f"SELECT {columns} FROM dbo.tblUserMaster ORDER BY user_name"
            )

        users = [
            {
                "user_code": row[0],
                "user_name": row[1],
                "businesstype": row[2],
                "city": row[3],
            }
            for row in cursor.fetchall()
        ]
        return json.dumps(users, ensure_ascii=False, default=str)
    except Exception:
        return "Could not retrieve users. Check the database connection and table schema."
    finally:
        if cursor:
            cursor.close()
        if con:
            con.close()



