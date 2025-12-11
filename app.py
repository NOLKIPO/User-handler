#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import subprocess
import os
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QTextEdit, QPushButton, QMessageBox, QFileDialog,
    QFormLayout, QDialog, QDialogButtonBox
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette, QColor


class SudoAuthDialog(QDialog):
    """Диалог для ввода пароля sudo"""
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


class SSHKeyManager(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()
        self.user_exists = False
        self.sudo_password = None

    def init_ui(self):
        title = QLabel("Менеджер SSH‑ключей (SFTP)")
        title.setStyleSheet("font-size: 16px; font-weight: bold; margin-bottom: 15px;")

        user_layout = QHBoxLayout()
        user_layout.addWidget(QLabel("Клиент:"))
        self.client_input = QLineEdit()
        self.client_input.setPlaceholderText("Введите клиента")
        user_layout.addWidget(self.client_input)

        user_layout.addWidget(QLabel("Рабочая станция:"))
        self.ws_input = QLineEdit()
        self.ws_input.setPlaceholderText("Введите рабочую станцию")
        user_layout.addWidget(self.ws_input)

        btn_layout = QHBoxLayout()
        self.check_user_btn = QPushButton("Проверить")
        self.create_user_btn = QPushButton("Создать")
        self.create_user_btn.setEnabled(False)
        btn_layout.addWidget(self.check_user_btn)
        btn_layout.addWidget(self.create_user_btn)

        self.key_input = QTextEdit()
        self.key_input.setPlaceholderText("Вставьте публичный SSH‑ключ (ssh-rsa AAA...)")

        action_btn_layout = QHBoxLayout()
        btn_load = QPushButton("Загрузить ключ из файла")
        btn_add = QPushButton("Добавить ключ")
        btn_clear = QPushButton("Очистить поля")
        action_btn_layout.addWidget(btn_load)
        action_btn_layout.addWidget(btn_add)
        action_btn_layout.addWidget(btn_clear)

        self.status = QTextEdit()
        self.status.setReadOnly(True)
        self.status.setMaximumHeight(150)

        main_layout = QVBoxLayout()
        main_layout.addWidget(title, alignment=Qt.AlignmentFlag.AlignCenter)
        main_layout.addLayout(user_layout)
        main_layout.addLayout(btn_layout)
        main_layout.addWidget(QLabel("SSH‑ключ:"))
        main_layout.addWidget(self.key_input)
        main_layout.addLayout(action_btn_layout)
        main_layout.addWidget(QLabel("Статус:"))
        main_layout.addWidget(self.status)

        self.setLayout(main_layout)
        self.setWindowTitle("SSH Key Manager — Astra Linux")
        self.resize(800, 600)

        btn_load.clicked.connect(self.load_key_from_file)
        btn_add.clicked.connect(self.add_key)
        btn_clear.clicked.connect(self.clear_fields)
        self.check_user_btn.clicked.connect(self.check_user)
        self.create_user_btn.clicked.connect(self.create_user)

    def load_key_from_file(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, "Открыть SSH‑ключ", "", "SSH Keys (*.pub);;Все файлы (*)"
        )
        if filename:
            try:
                with open(filename, 'r') as f:
                    self.key_input.setPlainText(f.read().strip())
                self.append_status(f"Ключ загружен из {filename}", "green")
            except Exception as e:
                self.append_status(f"Ошибка чтения файла: {e}", "red")

    def clear_fields(self):
        self.client_input.clear()
        self.ws_input.clear()
        self.key_input.clear()
        self.status.clear()
        self.user_exists = False
        self.create_user_btn.setEnabled(False)
        self.sudo_password = None

    def append_status(self, message, color="black"):
        color_map = {"green": "008000", "red": "FF0000", "blue": "0000FF"}
        html = f"<font color=\"#{color_map.get(color, '000000')}\">{message}</font>"
        self.status.append(html)

    def check_user(self):
        client = self.client_input.text().strip()
        ws = self.ws_input.text().strip()
        if not client or not ws:
            self.append_status("Ошибка: заполните поля 'Клиент' и 'Рабочая станция'", "red")
            return

        username = f"{client}-{ws}"
        try:
            result = subprocess.run(["id", username], capture_output=True, text=True)
            if result.returncode == 0:
                home_result = subprocess.run(
                    ["getent", "passwd", username],
                    capture_output=True, text=True, check=True
                )
                home_dir = home_result.stdout.strip().split(":")[5]
                self.user_exists = True
                self.create_user_btn.setEnabled(False)
                self.append_status(
                    f"Пользователь '{username}' существует.<br>"
                    f"Домашний каталог: {home_dir}", "blue"
                )
            else:
                self.user_exists = False
                self.create_user_btn.setEnabled(True)
                self.append_status(f"Пользователь '{username}' не найден. Можно создать.", "green")
        except Exception as e:
            self.append_status(f"Ошибка проверки пользователя: {e}", "red")
            self.user_exists = False
            self.create_user_btn.setEnabled(False)

    def request_sudo_password(self):
        dialog = SudoAuthDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.sudo_password = dialog.get_password()
            return True
        return False

    def create_user(self):
        client = self.client_input.text().strip()
        ws = self.ws_input.text().strip()
        if not client or not ws:
            self.append_status("Ошибка: заполните поля 'Клиент' и 'Рабочая станция'", "red")
            return

        username = f"{client}-{ws}"

        if self.sudo_password is None and not self.request_sudo_password():
            self.append_status("Операция отменена: пароль sudo не введён", "red")
            return

        try:
            script = (
                f"sudo -S groupadd {username} 2>/dev/null || true\n"
                f"sudo -S useradd -r -M -d /sftp/clients/{client}/workstations/{ws} "
                f"-g {username} -s /usr/sbin/nologin {username} 2>/dev/null || true\n"
                f"sudo -S mkdir -p /sftp/clients/{client}/workstations/{ws}/{{.ssh,in,out,visa}}\n"
                f"sudo -S chmod 700 /sftp/clients/{client}/workstations/{ws}/.ssh\n"
                f"sudo -S chmod 770 /sftp/clients/{client}/workstations/{ws}/in\n"
                f"sudo -S chmod 770 /sftp/clients/{client}/workstations/{ws}/out\n"
                f"sudo -S chmod 770 /sftp/clients/{client}/workstations/{ws}/visa\n"
                f"sudo -S chown -R {username}:{username} /sftp/clients/{client}/workstations/{ws}/in\n"
                f"sudo -S chown -R {username}:{username} /sftp/clients/{client}/workstations/{ws}/out\n"
                f"sudo -S chown -R {username}:{username} /sftp/clients/{client}/workstations/{ws}/visa\n"
                f"sudo -S chown {username}:{username} /sftp/clients/{client}/workstations/{ws}/.ssh\n"
                f"sudo -S chown -R root:root /sftp/clients/{client}/workstations/{ws}\n"
                f"sudo -S chmod 755 /sftp/clients/{client}/workstations/{ws}"
            )

            result = subprocess.run(
                ["bash", "-c", script],
                input=self.sudo_password + "\n",
                capture_output=True, text=True,
                timeout=30
            )

            if result.returncode == 0:
                home_dir = subprocess.run(
                    ["getent", "passwd", username],
                    capture_output=True, text=True, check=True
                ).stdout.strip().split(":")[5]

                self.append_status(
                    f"Пользователь '{username}' создан.<br>"
                    f"Домашний каталог: {home_dir}<br>"
                    f"Каталоги: .ssh, in, out, visa", "green"
                )
                self.user_exists = True
                self.create_user_btn.setEnabled(False)
            else:
                self.append_status(f"Ошибка при создании:<br>{result.stderr}", "red")

        except subprocess.TimeoutExpired:
            self.append_status("Ошибка: операция прервана по таймауту", "red")
        except Exception as e:
            self.append_status(f"Неожиданная ошибка: {e}", "red")

    def validate_inputs(self):
        client = self.client_input.text().strip()
        ws = self.ws_input.text().strip()
        key = self.key_input.toPlainText().strip()

        if not client:
            self.append_status("Ошибка: укажите клиента", "red")
            return False
        if not ws:
            self.append_status("Ошибка: укажите рабочую станцию", "red")
            return False
        if not key:
            self.append_status("Ошибка: вставьте SSH-ключ", "red")
            return False
        if not key.startswith(("ssh-rsa", "ssh-ed25519", "ecdsa-")):
            self.append_status("Ошибка: неверный формат ключа", "red")
            return False

        return f"{client}-{ws}", key

    def add_key(self):
        result = self.validate_inputs()
        if not result:
            return

        username, key = result
        ssh_dir = f"/sftp/clients/{username.split('-')[0]}/workstations/{username.split('-')[1]}/.ssh"
        authorized_keys = f"{ssh_dir}/authorized_keys"

        if self.sudo_password is None and not self.request_sudo_password():
            self.append_status("Операция отменена: пароль sudo не введён", "red")
            return

        try:
            script = (
                f"echo '{key}' | sudo -S tee -a {authorized_keys}\n"
                f"sudo -S chmod 600 {authorized_keys}\n"
                f"sudo -S chown {username}:{username} {authorized_keys}"
            )
            result = subprocess.run(
                ["bash", "-c", script],
                input=self.sudo_password + "\n",
                capture_output=True, text=True
            )

            if result.returncode == 0:
                self.append_status(f"Ключ добавлен для '{username}'", "green")
            else:
                self.append_status(f"Ошибка: {result.stderr}", "red")
        except Exception as e:
            self.append_status(f"Ошибка: {e}", "red")


def main():
    app = QApplication(sys.argv)
    window = SSHKeyManager()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()