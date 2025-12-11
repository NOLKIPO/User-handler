#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import subprocess
import os
import sqlite3
from datetime import datetime
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QTextEdit, QPushButton, QMessageBox, QFileDialog,
    QFormLayout, QDialog, QDialogButtonBox, QSplitter, QTableWidget,
    QTableWidgetItem, QHeaderView, QTabWidget, QGroupBox, QGridLayout,
    QComboBox
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette, QColor


class DatabaseManager:
    """Class to handle database operations"""
    
    def __init__(self, db_path="sftp_users.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize the database with required tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create clients table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS clients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                description TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Create workstations table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS workstations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                client_id INTEGER NOT NULL,
                description TEXT,
                status TEXT DEFAULT 'active',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (client_id) REFERENCES clients(id)
            )
        ''')
        
        # Create sftp_users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sftp_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                client_id INTEGER NOT NULL,
                workstation_id INTEGER NOT NULL,
                system_username TEXT,
                home_directory TEXT,
                group_name TEXT,
                ssh_public_key TEXT,
                config TEXT,
                status TEXT DEFAULT 'pending',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (client_id) REFERENCES clients(id),
                FOREIGN KEY (workstation_id) REFERENCES workstations(id)
            )
        ''')
        
        conn.commit()
        conn.close()


class SudoAuthDialog(QDialog):
    """Dialog for entering sudo password"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Аутентификация sudo")
        self.setModal(True)

        layout = QFormLayout()

        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("Введите пароль sudo...")

        layout.addRow("Пароль sudo:", self.password_input)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            Qt.Orientation.Horizontal, self
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.setLayout(layout)

    def get_password(self):
        return self.password_input.text()


class ThreePanelUI(QWidget):
    def __init__(self):
        super().__init__()
        self.db_manager = DatabaseManager()
        self.current_sudo_password = None
        self.init_ui()
        
    def init_ui(self):
        main_layout = QVBoxLayout()
        
        # Title
        title = QLabel("Менеджер SFTP пользователей (Astra Linux)")
        title.setStyleSheet("font-size: 16px; font-weight: bold; margin-bottom: 15px;")
        main_layout.addWidget(title, alignment=Qt.AlignmentFlag.AlignCenter)
        
        # Main splitter for three panels
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # Panel 1: Database Data (Read-only view)
        self.db_panel = self.create_db_panel()
        splitter.addWidget(self.db_panel)
        
        # Panel 2: Editable Data (Editable form)
        self.edit_panel = self.create_edit_panel()
        splitter.addWidget(self.edit_panel)
        
        # Panel 3: System State (Current system status)
        self.system_panel = self.create_system_panel()
        splitter.addWidget(self.system_panel)
        
        # Set sizes for equal distribution
        splitter.setSizes([400, 400, 400])
        
        main_layout.addWidget(splitter)
        
        # Action buttons
        button_layout = QHBoxLayout()
        self.sync_btn = QPushButton("Синхронизировать с системой")
        self.apply_changes_btn = QPushButton("Применить изменения")
        self.refresh_btn = QPushButton("Обновить")
        
        button_layout.addWidget(self.sync_btn)
        button_layout.addWidget(self.apply_changes_btn)
        button_layout.addWidget(self.refresh_btn)
        button_layout.addStretch()
        
        main_layout.addLayout(button_layout)
        
        self.setLayout(main_layout)
        self.setWindowTitle("SFTP User Manager — Astra Linux")
        self.resize(1400, 800)
        
        # Connect signals
        self.sync_btn.clicked.connect(self.sync_with_system)
        self.apply_changes_btn.clicked.connect(self.apply_changes)
        self.refresh_btn.clicked.connect(self.refresh_all_panels)
        
        # Initially populate the panels
        self.populate_db_panel()
        
    def create_db_panel(self):
        """Create the database data panel (read-only)"""
        panel = QWidget()
        layout = QVBoxLayout()
        
        panel.setTitle = lambda x: None  # dummy for compatibility
        
        # Clients table
        clients_label = QLabel("Клиенты:")
        self.clients_table = QTableWidget()
        self.clients_table.setColumnCount(4)
        self.clients_table.setHorizontalHeaderLabels(["ID", "Имя", "Описание", "Дата создания"])
        self.clients_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        # Workstations table
        workstations_label = QLabel("Рабочие станции:")
        self.workstations_table = QTableWidget()
        self.workstations_table.setColumnCount(5)
        self.workstations_table.setHorizontalHeaderLabels(["ID", "Имя", "Клиент ID", "Статус", "Описание"])
        self.workstations_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        # SFTP Users table
        users_label = QLabel("SFTP Пользователи:")
        self.users_table = QTableWidget()
        self.users_table.setColumnCount(7)
        self.users_table.setHorizontalHeaderLabels(["ID", "Логин", "Клиент ID", "WS ID", "Статус", "Директория", "Группа"])
        self.users_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        layout.addWidget(clients_label)
        layout.addWidget(self.clients_table)
        layout.addWidget(workstations_label)
        layout.addWidget(self.workstations_table)
        layout.addWidget(users_label)
        layout.addWidget(self.users_table)
        
        panel.setLayout(layout)
        return panel
    
    def create_edit_panel(self):
        """Create the editable data panel"""
        panel = QWidget()
        layout = QVBoxLayout()
        
        # Form for editing user data
        form_group = QGroupBox("Редактирование данных пользователя")
        form_layout = QFormLayout()
        
        # Client selection
        self.client_combo = QComboBox()
        self.client_combo.setEditable(True)
        form_layout.addRow("Клиент:", self.client_combo)
        
        # Workstation selection
        self.workstation_combo = QComboBox()
        self.workstation_combo.setEditable(True)
        form_layout.addRow("Рабочая станция:", self.workstation_combo)
        
        # Generated username field
        self.username_field = QLineEdit()
        self.username_field.setReadOnly(True)
        form_layout.addRow("Логин (генерируется):", self.username_field)
        
        # System username
        self.system_username_field = QLineEdit()
        form_layout.addRow("Системный логин:", self.system_username_field)
        
        # Home directory
        self.home_dir_field = QLineEdit()
        form_layout.addRow("Домашняя директория:", self.home_dir_field)
        
        # Group name
        self.group_field = QLineEdit()
        form_layout.addRow("Группа:", self.group_field)
        
        # SSH Public Key
        self.ssh_key_area = QTextEdit()
        self.ssh_key_area.setMaximumHeight(100)
        form_layout.addRow("SSH ключ:", self.ssh_key_area)
        
        # Config
        self.config_area = QTextEdit()
        self.config_area.setMaximumHeight(100)
        form_layout.addRow("Конфигурация:", self.config_area)
        
        # Status
        self.status_combo = QComboBox()
        self.status_combo.addItems(["pending", "active", "inactive", "suspended"])
        form_layout.addRow("Статус:", self.status_combo)
        
        form_group.setLayout(form_layout)
        
        # Action buttons for this panel
        action_layout = QHBoxLayout()
        self.create_user_btn = QPushButton("Создать пользователя")
        self.update_user_btn = QPushButton("Обновить пользователя")
        self.delete_user_btn = QPushButton("Удалить пользователя")
        
        action_layout.addWidget(self.create_user_btn)
        action_layout.addWidget(self.update_user_btn)
        action_layout.addWidget(self.delete_user_btn)
        
        layout.addWidget(form_group)
        layout.addLayout(action_layout)
        layout.addStretch()
        
        panel.setLayout(layout)
        
        # Connect signals
        self.client_combo.currentTextChanged.connect(self.on_client_changed)
        self.workstation_combo.currentTextChanged.connect(self.on_workstation_changed)
        self.create_user_btn.clicked.connect(self.create_user_from_form)
        self.update_user_btn.clicked.connect(self.update_user_from_form)
        self.delete_user_btn.clicked.connect(self.delete_user_from_form)
        
        return panel
    
    def create_system_panel(self):
        """Create the system state panel"""
        panel = QWidget()
        layout = QVBoxLayout()
        
        # System user info
        user_info_group = QGroupBox("Информация о пользователе в системе")
        user_info_layout = QFormLayout()
        
        self.system_user_exists = QLabel("Статус: Не проверено")
        self.system_user_exists.setStyleSheet("font-weight: bold;")
        user_info_layout.addRow("Наличие в системе:", self.system_user_exists)
        
        self.system_home_dir = QLabel("Директория: -")
        user_info_layout.addRow("Домашняя директория:", self.system_home_dir)
        
        self.system_groups = QLabel("Группы: -")
        user_info_layout.addRow("Группы:", self.system_groups)
        
        self.system_shell = QLabel("Оболочка: -")
        user_info_layout.addRow("Оболочка:", self.system_shell)
        
        user_info_group.setLayout(user_info_layout)
        
        # SSH keys info
        ssh_group = QGroupBox("SSH Ключи")
        ssh_layout = QVBoxLayout()
        
        self.ssh_keys_display = QTextEdit()
        self.ssh_keys_display.setReadOnly(True)
        self.ssh_keys_display.setMaximumHeight(150)
        ssh_layout.addWidget(self.ssh_keys_display)
        
        ssh_action_layout = QHBoxLayout()
        self.load_ssh_keys_btn = QPushButton("Загрузить ключи")
        self.add_ssh_key_btn = QPushButton("Добавить ключ")
        ssh_action_layout.addWidget(self.load_ssh_keys_btn)
        ssh_action_layout.addWidget(self.add_ssh_key_btn)
        
        ssh_layout.addLayout(ssh_action_layout)
        ssh_group.setLayout(ssh_layout)
        
        # Directories info
        dirs_group = QGroupBox("Директории")
        dirs_layout = QVBoxLayout()
        
        self.directories_display = QTextEdit()
        self.directories_display.setReadOnly(True)
        self.directories_display.setMaximumHeight(150)
        dirs_layout.addWidget(self.directories_display)
        
        dirs_action_layout = QHBoxLayout()
        self.refresh_dirs_btn = QPushButton("Обновить директории")
        self.create_dirs_btn = QPushButton("Создать директории")
        dirs_action_layout.addWidget(self.refresh_dirs_btn)
        dirs_action_layout.addWidget(self.create_dirs_btn)
        
        dirs_layout.addLayout(dirs_action_layout)
        dirs_group.setLayout(dirs_layout)
        
        layout.addWidget(user_info_group)
        layout.addWidget(ssh_group)
        layout.addWidget(dirs_group)
        layout.addStretch()
        
        panel.setLayout(layout)
        
        # Connect signals
        self.load_ssh_keys_btn.clicked.connect(self.load_ssh_keys)
        self.add_ssh_key_btn.clicked.connect(self.add_ssh_key_to_system)
        self.refresh_dirs_btn.clicked.connect(self.refresh_directories)
        self.create_dirs_btn.clicked.connect(self.create_directories)
        
        return panel
    
    def populate_db_panel(self):
        """Populate the database panel with data from the database"""
        # Populate clients table
        conn = sqlite3.connect(self.db_manager.db_path)
        cursor = conn.cursor()
        
        # Load clients
        cursor.execute("SELECT id, name, description, created_at FROM clients ORDER BY name")
        clients = cursor.fetchall()
        
        self.clients_table.setRowCount(len(clients))
        for i, client in enumerate(clients):
            for j, value in enumerate(client):
                item = QTableWidgetItem(str(value))
                self.clients_table.setItem(i, j, item)
        
        # Load workstations
        cursor.execute("""
            SELECT w.id, w.name, w.client_id, w.status, w.description 
            FROM workstations w 
            LEFT JOIN clients c ON w.client_id = c.id 
            ORDER BY c.name, w.name
        """)
        workstations = cursor.fetchall()
        
        self.workstations_table.setRowCount(len(workstations))
        for i, ws in enumerate(workstations):
            for j, value in enumerate(ws):
                item = QTableWidgetItem(str(value))
                self.workstations_table.setItem(i, j, item)
        
        # Load SFTP users
        cursor.execute("""
            SELECT su.id, su.username, su.client_id, su.workstation_id, su.status, 
                   su.home_directory, su.group_name 
            FROM sftp_users su
            ORDER BY su.username
        """)
        users = cursor.fetchall()
        
        self.users_table.setRowCount(len(users))
        for i, user in enumerate(users):
            for j, value in enumerate(user):
                item = QTableWidgetItem(str(value))
                self.users_table.setItem(i, j, item)
        
        conn.close()
        
        # Update combo boxes
        self.update_client_combo()
        self.update_workstation_combo()
    
    def update_client_combo(self):
        """Update the client combo box with current clients"""
        self.client_combo.clear()
        conn = sqlite3.connect(self.db_manager.db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT name FROM clients ORDER BY name")
        clients = cursor.fetchall()
        
        for client in clients:
            self.client_combo.addItem(client[0])
        
        conn.close()
    
    def update_workstation_combo(self):
        """Update the workstation combo box with current workstations"""
        self.workstation_combo.clear()
        conn = sqlite3.connect(self.db_manager.db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT name FROM workstations ORDER BY name")
        workstations = cursor.fetchall()
        
        for ws in workstations:
            self.workstation_combo.addItem(ws[0])
        
        conn.close()
    
    def on_client_changed(self):
        """Handle client selection change"""
        client = self.client_combo.currentText()
        workstation = self.workstation_combo.currentText()
        
        if client and workstation:
            # Generate username
            username = f"{client}-{workstation}"
            self.username_field.setText(username)
            
            # Load existing user data if exists
            self.load_user_data(username)
    
    def on_workstation_changed(self):
        """Handle workstation selection change"""
        client = self.client_combo.currentText()
        workstation = self.workstation_combo.currentText()
        
        if client and workstation:
            # Generate username
            username = f"{client}-{workstation}"
            self.username_field.setText(username)
            
            # Load existing user data if exists
            self.load_user_data(username)
    
    def load_user_data(self, username):
        """Load user data from database based on username"""
        conn = sqlite3.connect(self.db_manager.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT su.system_username, su.home_directory, su.group_name, 
                   su.ssh_public_key, su.config, su.status
            FROM sftp_users su
            WHERE su.username = ?
        """, (username,))
        
        result = cursor.fetchone()
        
        if result:
            system_username, home_dir, group_name, ssh_key, config, status = result
            
            self.system_username_field.setText(system_username or username)
            self.home_dir_field.setText(home_dir or "")
            self.group_field.setText(group_name or "")
            self.ssh_key_area.setPlainText(ssh_key or "")
            self.config_area.setPlainText(config or "")
            
            index = self.status_combo.findText(status)
            if index >= 0:
                self.status_combo.setCurrentIndex(index)
        else:
            # Clear fields if user doesn't exist in DB
            self.system_username_field.setText("")
            self.home_dir_field.setText("")
            self.group_field.setText("")
            self.ssh_key_area.setPlainText("")
            self.config_area.setPlainText("")
            self.status_combo.setCurrentIndex(0)
        
        conn.close()
        
        # Update system panel with current system state
        self.update_system_state(username)
    
    def update_system_state(self, username):
        """Update the system state panel with current system information"""
        try:
            # Check if user exists in system
            result = subprocess.run(["id", username], capture_output=True, text=True)
            if result.returncode == 0:
                self.system_user_exists.setText("Статус: Существует в системе")
                self.system_user_exists.setStyleSheet("color: green; font-weight: bold;")
                
                # Get user details
                user_details = subprocess.run(
                    ["getent", "passwd", username],
                    capture_output=True, text=True, check=True
                )
                
                if user_details.stdout:
                    parts = user_details.stdout.strip().split(":")
                    home_dir = parts[5]
                    shell = parts[6]
                    
                    self.system_home_dir.setText(f"Директория: {home_dir}")
                    self.system_shell.setText(f"Оболочка: {shell}")
                    
                    # Get groups
                    groups_result = subprocess.run(
                        ["groups", username],
                        capture_output=True, text=True
                    )
                    if groups_result.returncode == 0:
                        self.system_groups.setText(f"Группы: {groups_result.stdout.strip()}")
                    
                    # Check for SSH keys
                    self.load_ssh_keys()
                    # Refresh directories
                    self.refresh_directories()
            else:
                self.system_user_exists.setText("Статус: НЕ существует в системе")
                self.system_user_exists.setStyleSheet("color: red; font-weight: bold;")
                self.system_home_dir.setText("Директория: -")
                self.system_groups.setText("Группы: -")
                self.system_shell.setText("Оболочка: -")
                self.ssh_keys_display.setPlainText("")
                self.directories_display.setPlainText("")
                
        except Exception as e:
            self.system_user_exists.setText(f"Ошибка проверки: {str(e)}")
            self.system_user_exists.setStyleSheet("color: orange; font-weight: bold;")
    
    def load_ssh_keys(self):
        """Load SSH keys from the system for the current user"""
        username = self.username_field.text()
        if not username:
            return
            
        try:
            # Determine home directory
            user_details = subprocess.run(
                ["getent", "passwd", username],
                capture_output=True, text=True
            )
            
            if user_details.returncode == 0:
                home_dir = user_details.stdout.strip().split(":")[5]
                authorized_keys_path = f"{home_dir}/.ssh/authorized_keys"
                
                if os.path.exists(authorized_keys_path):
                    with open(authorized_keys_path, 'r') as f:
                        keys = f.read()
                    self.ssh_keys_display.setPlainText(keys)
                else:
                    self.ssh_keys_display.setPlainText("# Файл authorized_keys не найден")
            else:
                self.ssh_keys_display.setPlainText("# Пользователь не существует в системе")
        except Exception as e:
            self.ssh_keys_display.setPlainText(f"# Ошибка загрузки ключей: {str(e)}")
    
    def refresh_directories(self):
        """Refresh directory information for the current user"""
        username = self.username_field.text()
        if not username:
            return
            
        try:
            # Determine home directory
            user_details = subprocess.run(
                ["getent", "passwd", username],
                capture_output=True, text=True
            )
            
            if user_details.returncode == 0:
                home_dir = user_details.stdout.strip().split(":")[5]
                
                if os.path.exists(home_dir):
                    import stat
                    dir_info = []
                    
                    for item in os.listdir(home_dir):
                        item_path = os.path.join(home_dir, item)
                        mode = os.stat(item_path).st_mode
                        perms = stat.filemode(mode)
                        
                        if os.path.isdir(item_path):
                            dir_info.append(f"[DIR] {item} - {perms}")
                        else:
                            dir_info.append(f"[FILE] {item} - {perms}")
                    
                    self.directories_display.setPlainText("\n".join(dir_info))
                else:
                    self.directories_display.setPlainText("# Домашняя директория не существует")
            else:
                self.directories_display.setPlainText("# Пользователь не существует в системе")
        except Exception as e:
            self.directories_display.setPlainText(f"# Ошибка получения информации о директориях: {str(e)}")
    
    def create_user_from_form(self):
        """Create a user based on form data"""
        client = self.client_combo.currentText().strip()
        workstation = self.workstation_combo.currentText().strip()
        
        if not client or not workstation:
            QMessageBox.warning(self, "Ошибка", "Заполните поля 'Клиент' и 'Рабочая станция'")
            return
        
        username = f"{client}-{workstation}"
        system_username = self.system_username_field.text().strip() or username
        home_dir = self.home_dir_field.text().strip()
        group_name = self.group_field.text().strip() or system_username
        ssh_key = self.ssh_key_area.toPlainText().strip()
        config = self.config_area.toPlainText().strip()
        status = self.status_combo.currentText()
        
        # Request sudo password if not already stored
        if self.current_sudo_password is None:
            dialog = SudoAuthDialog(self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.current_sudo_password = dialog.get_password()
            else:
                QMessageBox.information(self, "Отмена", "Операция отменена: пароль sudo не введен")
                return
        
        try:
            # Create directories structure
            if not home_dir:
                home_dir = f"/sftp/clients/{client}/workstations/{workstation}"
            
            script = (
                f"sudo -S groupadd {group_name} 2>/dev/null || true\n"
                f"sudo -S useradd -r -M -d {home_dir} "
                f"-g {group_name} -s /usr/sbin/nologin {system_username} 2>/dev/null || true\n"
                f"sudo -S mkdir -p {home_dir}/{{.ssh,in,out,visa}}\n"
                f"sudo -S chmod 700 {home_dir}/.ssh\n"
                f"sudo -S chmod 770 {home_dir}/in\n"
                f"sudo -S chmod 770 {home_dir}/out\n"
                f"sudo -S chmod 770 {home_dir}/visa\n"
                f"sudo -S chown -R {system_username}:{group_name} {home_dir}/in\n"
                f"sudo -S chown -R {system_username}:{group_name} {home_dir}/out\n"
                f"sudo -S chown -R {system_username}:{group_name} {home_dir}/visa\n"
                f"sudo -S chown {system_username}:{group_name} {home_dir}/.ssh\n"
                f"sudo -S chown -R root:root {home_dir}\n"
                f"sudo -S chmod 755 {home_dir}"
            )
            
            if ssh_key:
                # Add SSH key to authorized_keys
                script += f"\necho '{ssh_key}' | sudo -S tee {home_dir}/.ssh/authorized_keys\n"
                script += f"sudo -S chmod 600 {home_dir}/.ssh/authorized_keys\n"
                script += f"sudo -S chown {system_username}:{group_name} {home_dir}/.ssh/authorized_keys"
            
            result = subprocess.run(
                ["bash", "-c", script],
                input=self.current_sudo_password + "\n",
                capture_output=True, text=True,
                timeout=30
            )
            
            if result.returncode == 0:
                # Save to database
                conn = sqlite3.connect(self.db_manager.db_path)
                cursor = conn.cursor()
                
                cursor.execute("""
                    INSERT OR REPLACE INTO sftp_users 
                    (username, client_id, workstation_id, system_username, home_directory, 
                     group_name, ssh_public_key, config, status, updated_at)
                    VALUES (?, ?, 
                           (SELECT id FROM clients WHERE name = ? LIMIT 1),
                           (SELECT id FROM workstations WHERE name = ? LIMIT 1),
                           ?, ?, ?, ?, ?, datetime('now'))
                """, (username, client, workstation, system_username, home_dir, group_name, ssh_key, config, status))
                
                conn.commit()
                conn.close()
                
                QMessageBox.information(self, "Успех", f"Пользователь '{system_username}' создан")
                
                # Refresh panels
                self.populate_db_panel()
                self.update_system_state(username)
            else:
                QMessageBox.critical(self, "Ошибка", f"Ошибка при создании пользователя:\n{result.stderr}")
                
        except subprocess.TimeoutExpired:
            QMessageBox.critical(self, "Ошибка", "Операция прервана по таймауту")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Неожиданная ошибка: {str(e)}")
    
    def update_user_from_form(self):
        """Update user based on form data"""
        username = self.username_field.text().strip()
        if not username:
            QMessageBox.warning(self, "Ошибка", "Выберите пользователя для обновления")
            return
        
        system_username = self.system_username_field.text().strip() or username
        home_dir = self.home_dir_field.text().strip()
        group_name = self.group_field.text().strip()
        ssh_key = self.ssh_key_area.toPlainText().strip()
        config = self.config_area.toPlainText().strip()
        status = self.status_combo.currentText()
        
        # Update database
        conn = sqlite3.connect(self.db_manager.db_path)
        cursor = conn.cursor()
        
        client = self.client_combo.currentText()
        workstation = self.workstation_combo.currentText()
        
        cursor.execute("""
            UPDATE sftp_users 
            SET system_username=?, home_directory=?, group_name=?, 
                ssh_public_key=?, config=?, status=?, updated_at=datetime('now')
            WHERE username=? AND client_id=(SELECT id FROM clients WHERE name=? LIMIT 1)
                  AND workstation_id=(SELECT id FROM workstations WHERE name=? LIMIT 1)
        """, (system_username, home_dir, group_name, ssh_key, config, status, username, client, workstation))
        
        if cursor.rowcount > 0:
            conn.commit()
            QMessageBox.information(self, "Успех", f"Данные пользователя '{username}' обновлены в базе данных")
            
            # If SSH key was changed, update in system too
            if ssh_key:
                self.update_ssh_key_in_system(username, ssh_key)
        else:
            # If user doesn't exist in DB, create it
            cursor.execute("""
                INSERT INTO sftp_users 
                (username, client_id, workstation_id, system_username, home_directory, 
                 group_name, ssh_public_key, config, status)
                VALUES (?, 
                       (SELECT id FROM clients WHERE name = ? LIMIT 1),
                       (SELECT id FROM workstations WHERE name = ? LIMIT 1),
                       ?, ?, ?, ?, ?, ?)
            """, (username, client, workstation, system_username, home_dir, group_name, ssh_key, config, status))
            
            conn.commit()
            QMessageBox.information(self, "Успех", f"Пользователь '{username}' добавлен в базу данных")
        
        conn.close()
        
        # Refresh panels
        self.populate_db_panel()
        self.update_system_state(username)
    
    def delete_user_from_form(self):
        """Delete user from database and optionally from system"""
        username = self.username_field.text().strip()
        if not username:
            QMessageBox.warning(self, "Ошибка", "Выберите пользователя для удаления")
            return
        
        reply = QMessageBox.question(
            self, "Подтверждение", 
            f"Вы действительно хотите удалить пользователя '{username}'?\n\n"
            "Это действие удалит запись из базы данных. Удалить также из системы?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel
        )
        
        if reply == QMessageBox.StandardButton.Cancel:
            return
        
        if reply == QMessageBox.StandardButton.Yes:
            # Also remove from system
            if self.current_sudo_password is None:
                dialog = SudoAuthDialog(self)
                if dialog.exec() == QDialog.DialogCode.Accepted:
                    self.current_sudo_password = dialog.get_password()
                else:
                    QMessageBox.information(self, "Отмена", "Операция отменена: пароль sudo не введен")
                    return
            
            try:
                script = f"sudo -S userdel {username} 2>/dev/null || true\nsudo -S groupdel {username} 2>/dev/null || true"
                
                result = subprocess.run(
                    ["bash", "-c", script],
                    input=self.current_sudo_password + "\n",
                    capture_output=True, text=True
                )
                
                if result.returncode != 0:
                    QMessageBox.warning(self, "Предупреждение", f"Ошибка при удалении из системы:\n{result.stderr}")
            
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Ошибка при удалении из системы: {str(e)}")
        
        # Remove from database
        conn = sqlite3.connect(self.db_manager.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            DELETE FROM sftp_users 
            WHERE username=? AND client_id=(SELECT id FROM clients WHERE name=? LIMIT 1)
                  AND workstation_id=(SELECT id FROM workstations WHERE name=? LIMIT 1)
        """, (username, self.client_combo.currentText(), self.workstation_combo.currentText()))
        
        conn.commit()
        conn.close()
        
        QMessageBox.information(self, "Успех", f"Пользователь '{username}' удален")
        
        # Refresh panels
        self.populate_db_panel()
        self.update_system_state(username)
    
    def update_ssh_key_in_system(self, username, ssh_key):
        """Update SSH key in the system for the specified user"""
        if self.current_sudo_password is None:
            dialog = SudoAuthDialog(self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.current_sudo_password = dialog.get_password()
            else:
                QMessageBox.information(self, "Отмена", "Операция отменена: пароль sudo не введен")
                return
        
        try:
            # Get user's home directory
            user_details = subprocess.run(
                ["getent", "passwd", username],
                capture_output=True, text=True, check=True
            )
            
            home_dir = user_details.stdout.strip().split(":")[5]
            ssh_dir = f"{home_dir}/.ssh"
            authorized_keys = f"{ssh_dir}/authorized_keys"
            
            # Create script to update SSH key
            script = (
                f"sudo -S mkdir -p {ssh_dir}\n"
                f"echo '{ssh_key}' | sudo -S tee {authorized_keys}\n"
                f"sudo -S chmod 600 {authorized_keys}\n"
                f"sudo -S chown {username}:{username} {authorized_keys}"
            )
            
            result = subprocess.run(
                ["bash", "-c", script],
                input=self.current_sudo_password + "\n",
                capture_output=True, text=True
            )
            
            if result.returncode == 0:
                QMessageBox.information(self, "Успех", f"SSH ключ обновлен для '{username}'")
            else:
                QMessageBox.critical(self, "Ошибка", f"Ошибка при обновлении SSH ключа:\n{result.stderr}")
                
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Ошибка при обновлении SSH ключа: {str(e)}")
    
    def sync_with_system(self):
        """Sync database with actual system state"""
        # This would compare database entries with actual system users
        # and update status accordingly
        QMessageBox.information(self, "Информация", "Функция синхронизации с системой в разработке")
    
    def apply_changes(self):
        """Apply changes from editable panel to system"""
        QMessageBox.information(self, "Информация", "Функция применения изменений в разработке")
    
    def refresh_all_panels(self):
        """Refresh all panels with latest data"""
        self.populate_db_panel()
        
        current_username = self.username_field.text()
        if current_username:
            self.update_system_state(current_username)


def main():
    app = QApplication(sys.argv)
    window = ThreePanelUI()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()