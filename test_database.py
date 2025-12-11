#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sqlite3
import os

def test_database():
    """Test the database functionality of the enhanced app"""
    
    # Import the DatabaseManager from our enhanced app
    from enhanced_app import DatabaseManager
    
    print("Testing database functionality...")
    
    # Create database manager instance
    db_manager = DatabaseManager("test_sftp_users.db")
    
    # Test inserting some sample data
    conn = sqlite3.connect(db_manager.db_path)
    cursor = conn.cursor()
    
    # Insert test client
    cursor.execute("INSERT OR REPLACE INTO clients (name, description) VALUES (?, ?)", 
                   ("test_client", "Test client for SFTP"))
    
    # Get the client ID
    client_id = cursor.lastrowid
    if not client_id:
        cursor.execute("SELECT id FROM clients WHERE name = ?", ("test_client",))
        client_id = cursor.fetchone()[0]
    
    # Insert test workstation
    cursor.execute("INSERT OR REPLACE INTO workstations (name, client_id, description) VALUES (?, ?, ?)", 
                   ("test_ws", client_id, "Test workstation"))
    
    # Get the workstation ID
    cursor.execute("SELECT id FROM workstations WHERE name = ?", ("test_ws",))
    workstation_id = cursor.fetchone()[0]
    
    # Insert test SFTP user
    cursor.execute("""
        INSERT OR REPLACE INTO sftp_users 
        (username, client_id, workstation_id, system_username, home_directory, group_name, ssh_public_key, config, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, ("test_client-test_ws", client_id, workstation_id, "test_client-test_ws", 
          "/sftp/clients/test_client/workstations/test_ws", "test_client-test_ws", 
          "ssh-rsa AAAAB3NzaC1yc2E... test@example.com", '{"max_sessions": 5}', "active"))
    
    conn.commit()
    conn.close()
    
    print("✓ Database tables created successfully")
    print("✓ Sample data inserted successfully")
    
    # Verify data was inserted
    conn = sqlite3.connect(db_manager.db_path)
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM clients")
    client_count = cursor.fetchone()[0]
    print(f"✓ Clients in database: {client_count}")
    
    cursor.execute("SELECT COUNT(*) FROM workstations")
    ws_count = cursor.fetchone()[0]
    print(f"✓ Workstations in database: {ws_count}")
    
    cursor.execute("SELECT COUNT(*) FROM sftp_users")
    user_count = cursor.fetchone()[0]
    print(f"✓ SFTP users in database: {user_count}")
    
    conn.close()
    
    # Show sample data
    conn = sqlite3.connect(db_manager.db_path)
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM sftp_users")
    users = cursor.fetchall()
    print("\nSample user data:")
    for user in users:
        print(f"  ID: {user[0]}, Username: {user[1]}, Status: {user[8]}")
    
    conn.close()
    
    # Clean up test database
    if os.path.exists("test_sftp_users.db"):
        os.remove("test_sftp_users.db")
        print("\n✓ Test database cleaned up")
    
    print("\n✓ Database functionality test completed successfully!")

if __name__ == "__main__":
    test_database()