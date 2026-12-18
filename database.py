"""SQL Server connection helpers for the student enrollment tools."""

import os
from dotenv import load_dotenv
import pyodbc

load_dotenv()

def getConnection():
    """Return a pyodbc connection and cursor for the configured SQL Server."""
    driver = os.getenv("SQLSERVER_DRIVER", "ODBC Driver 17 for SQL Server")
    host = os.getenv("SQLSERVER_HOST", "KOLL150")
    port = os.getenv("SQLSERVER_PORT", "").strip()
    database = os.getenv("SQLSERVER_DATABASE", "MJP")
    user = os.getenv("SQLSERVER_USER", "sa")
    password = os.getenv("SQLSERVER_PASSWORD")
    trust_certificate = os.getenv("SQLSERVER_TRUST_SERVER_CERTIFICATE", "yes")

    if not password:
        raise RuntimeError("SQLSERVER_PASSWORD is not set. Add it to your local .env file.")

    server = f"{host},{port}" if port else host
    connection_string = (
        f"DRIVER={{{driver}}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        f"UID={user};"
        f"PWD={password};"
        f"TrustServerCertificate={trust_certificate};"
    )
    con = pyodbc.connect(connection_string)
    return (con, con.cursor())
