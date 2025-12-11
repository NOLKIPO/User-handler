# Database Schema Proposal for SFTP User Management System

## Database Tables

### 1. clients table
```sql
CREATE TABLE clients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    description TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

### 2. workstations table
```sql
CREATE TABLE workstations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    client_id INTEGER NOT NULL,
    description TEXT,
    status TEXT DEFAULT 'active', -- active, inactive, suspended
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_id) REFERENCES clients(id)
);
```

### 3. sftp_users table
```sql
CREATE TABLE sftp_users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL, -- formatted as {client}-{workstation}
    client_id INTEGER NOT NULL,
    workstation_id INTEGER NOT NULL,
    system_username TEXT, -- actual system username
    home_directory TEXT,
    group_name TEXT,
    ssh_public_key TEXT,
    config TEXT, -- JSON or text configuration
    status TEXT DEFAULT 'pending', -- pending, active, inactive, suspended
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (client_id) REFERENCES clients(id),
    FOREIGN KEY (workstation_id) REFERENCES workstations(id)
);
```

### 4. user_permissions table
```sql
CREATE TABLE user_permissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sftp_user_id INTEGER NOT NULL,
    directory_path TEXT NOT NULL,
    permission_type TEXT NOT NULL, -- read, write, execute
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (sftp_user_id) REFERENCES sftp_users(id)
);
```

## Data Fields for UI

From the database, we can extract these key fields for SFTP user creation:

### From clients table:
- Client name
- Description

### From workstations table:
- Workstation name
- Status
- Description

### From sftp_users table:
- Username (formatted as {client}-{workstation})
- System username
- Home directory path
- Group name
- SSH public key
- Configuration settings
- User status

### From user_permissions table:
- Directory permissions
- Access types

## System State Information

Current system state includes:
- Actual user existence in system (`id` command)
- Home directory path (`getent passwd`)
- SSH keys in authorized_keys file
- Directory permissions
- User groups
- Service status (SFTP/SSH service)

## Proposed UI Layout

The UI will have three main areas:

### 1. Database Data Panel (Read-only view)
- Shows data from connected database
- Displays clients, workstations, and existing SFTP users
- Color-coded status indicators

### 2. Editable Data Panel (Editable form)
- Form fields to modify user data
- Input validation
- Create/edit functionality

### 3. System State Panel (Current system status)
- Shows actual system state for the selected user
- Indicates if user exists in system
- Shows home directory and permissions
- SSH key status
- Sync status between DB and system

This approach allows administrators to manage SFTP users with a clear separation between database records, intended changes, and actual system state.