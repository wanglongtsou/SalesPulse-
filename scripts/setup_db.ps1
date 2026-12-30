# SalesPulse — Native Windows PostgreSQL 18 Initialization Script
# Creates an isolated database `salespulse` and role `salespulse_app` without
# touching any unrelated database or service.
# Usage:
#   pwsh -File scripts/setup_db.ps1 -AdminUser postgres -Port 5432

param(
    [string]$AdminUser = "postgres",
    [string]$DbHost = "127.0.0.1",
    [int]$Port = 5432,
    [string]$DbName = "salespulse",
    [string]$AppRole = "salespulse_app"
)

$psql = "C:\Program Files\PostgreSQL\18\bin\psql.exe"
if (-not (Test-Path $psql)) {
    $cmd = Get-Command psql -ErrorAction SilentlyContinue
    if ($cmd) { $psql = $cmd.Source } else {
        Write-Error "psql.exe not found. Please install PostgreSQL 18 or add psql to PATH."
        exit 1
    }
}

$securePwd = Read-Host -AsSecureString "Enter new password for role '$AppRole'"
$plainPwd = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePwd)
)
if ([string]::IsNullOrWhiteSpace($plainPwd)) {
    Write-Error "Password cannot be empty."
    exit 1
}

$sql = @"
DO `$`$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '$AppRole') THEN
        CREATE ROLE $AppRole WITH LOGIN PASSWORD '$plainPwd';
    END IF;
END
`$`$;
SELECT 'CREATE DATABASE $DbName OWNER $AppRole'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$DbName')\gexec
\c $DbName
CREATE SCHEMA IF NOT EXISTS sim_truth AUTHORIZATION $AppRole;
GRANT ALL PRIVILEGES ON SCHEMA public TO $AppRole;
GRANT ALL PRIVILEGES ON SCHEMA sim_truth TO $AppRole;
"@

Write-Host "Connecting to PostgreSQL at $DbHost`:$Port as '$AdminUser'..."
$sql | & $psql -h $DbHost -p $Port -U $AdminUser -d postgres -v ON_ERROR_STOP=1
Write-Host "Done. Update .env with DATABASE_URL=postgresql+psycopg://$AppRole`:<password>@$DbHost`:$Port/$DbName"
