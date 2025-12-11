import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import json
import subprocess
import os
import pwd
import grp
from dotenv import load_dotenv
import threading
import tempfile
from datetime import datetime

# Загрузка переменных окружения
load_dotenv()

class SFTPUserManager:
    def __init__(self, root):
        self.root = root
        self.root.title("Управление SFTP пользователями (Демо)")
        self.root.geometry("1400x800")

        # Загрузка демо-данных
        self.demo_data = self.load_demo_data()

        # Создание интерфейса
        self.create_widgets()

        # Загрузка данных
        self.load_database_data()
        
        # Создание группы sftp-admin при запуске
        self.create_sftp_admin_group()

    def load_demo_data(self):
        """Загрузка демо-данных из JSON файла"""
        try:
            with open('demo_data.json', 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            # Если файл не найден, создаем демо-данные
            demo_data = [
                {
                    "user_id": 1,
                    "login": "ivanov",
                    "email": "ivanov@example.com",
                    "first_name": "Иван",
                    "last_name": "Иванов",
                    "proposed_client": "client1",
                    "proposed_ws": "ws1",
                    "status": "approved",
                    "proposed_ssh_public_key": "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQDh8BxnQlFbL0KgqcFaoEYQTBjHd3xnMqO6f55Jq/KP1Yt9VGsUvLkHggRz3XGqJl+qqgSZp/NrHDlySKsLGTw3wk0ImiIGKh2umqFdJr6NRq8WLB/XHqcieIFuDijcb4oJqUKHCjTcfBQ5ckvtlHJ8hg6uRXjraAXU51WQGG1hAMliYYrpAwq95pobJzP4r8GmhoHQYNFCqeZdUfyjdDsTkx49NJEdauaPq8yJaX2Li+jw+GV4fvvbnxvpw7YCj+tLkVD9V4Aa+ykSP+6ZOWuJ/E0Ahc4Nu9taqQRH5SawGD5VxZRqjGZQeNcDtJpgwK2MuXR08ZUBvDl+2s3d demo-key"
                },
                {
                    "user_id": 2,
                    "login": "petrov",
                    "email": "petrov@example.com",
                    "first_name": "Петр",
                    "last_name": "Петров",
                    "proposed_client": "client2",
                    "proposed_ws": "ws2",
                    "status": "pending",
                    "proposed_ssh_public_key": "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQDF5UD8FSWhgmJ04eKWL8XhvrGN1pTFfYGnMlhc0J+cA9X2e6c5Z5Jq/KP1Yt9VGsUvLkHggRz3XGqJl+qqgSZp/NrHDlySKsLGTw3wk0ImiIGKh2umqFdJr6NRq8WLB/XHqcieIFuDijcb4oJqUKHCjTcfBQ5ckvtlHJ8hg6uRXjraAXU51WQGG1hAMliYYrpAwq95pobJzP4r8GmhoHQYNFCqeZdUfyjdDsTkx49NJEdauaPq8yJaX2Li+jw+GV4fvvbnxvpw7YCj+tLkVD9V4Aa+ykSP+6ZOWuJ/E0Ahc4Nu9taqQRH5SawGD5VxZRqjGZQeNcDtJpgwK2MuXR08ZUBvDl+2s3d demo-key2"
                }
            ]
            with open('demo_data.json', 'w', encoding='utf-8') as f:
                json.dump(demo_data, f, ensure_ascii=False, indent=2)
            return demo_data
        except Exception as e:
            print(f"Ошибка загрузки демо-данных: {e}")
            return []

    def create_widgets(self):
        """Создание элементов интерфейса"""
        # Основной фрейм с тремя колонками
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Левая панель - данные из базы
        left_frame = ttk.LabelFrame(main_frame, text="Данные из базы (users & workstations)", padding=10)
        left_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 5))

        # Таблица для отображения данных из базы
        columns = ("ID", "Login", "Email", "Client", "Workstation", "Status", "SSH Key", "First Name", "Last Name")
        self.database_tree = ttk.Treeview(left_frame, columns=columns, show="headings", height=20)
        
        for col in columns:
            self.database_tree.heading(col, text=col)
            self.database_tree.column(col, width=100)

        # Добавление скроллбара
        db_scrollbar = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.database_tree.yview)
        self.database_tree.configure(yscrollcommand=db_scrollbar.set)

        self.database_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        db_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Привязка события выбора к обновлению редактируемого поля
        self.database_tree.bind("<<TreeviewSelect>>", self.on_database_select)

        # Центральная панель - редактируемые данные
        center_frame = ttk.LabelFrame(main_frame, text="Редактируемые данные", padding=10)
        center_frame.grid(row=0, column=1, sticky="nsew", padx=5)

        # Настройка веса колонок
        main_frame.columnconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.columnconfigure(2, weight=1)

        # Форма редактирования
        self.edit_form = self.create_edit_form(center_frame)

        # Кнопки синхронизации
        sync_frame = ttk.Frame(center_frame)
        sync_frame.pack(pady=10)

        self.btn_to_system = ttk.Button(sync_frame, text="→ В систему", command=self.send_to_system)
        self.btn_to_system.pack(side=tk.LEFT, padx=5)

        self.btn_to_db = ttk.Button(sync_frame, text="← Из системы", command=self.send_to_database)
        self.btn_to_db.pack(side=tk.LEFT, padx=5)

        # Правая панель - текущее состояние системы
        right_frame = ttk.LabelFrame(main_frame, text="Текущее состояние системы", padding=10)
        right_frame.grid(row=0, column=2, sticky="nsew", padx=(5, 0))

        # Текстовое поле для отображения состояния системы
        self.system_state_text = scrolledtext.ScrolledText(right_frame, wrap=tk.WORD, width=40, height=20)
        self.system_state_text.pack(fill=tk.BOTH, expand=True)

        # Кнопка обновления
        refresh_btn = ttk.Button(right_frame, text="Обновить", command=self.refresh_system_state)
        refresh_btn.pack(pady=5)

    def create_edit_form(self, parent):
        """Создание формы редактирования"""
        form_frame = ttk.Frame(parent)
        form_frame.pack(fill=tk.X, pady=5)

        # Поля формы
        fields = [
            ("user_id", "ID пользователя"),
            ("login", "Логин"),
            ("client", "Клиент"),
            ("workstation", "Рабочее место"),
            ("status", "Статус (pending/approved)"),
            ("ssh_key", "SSH ключ"),
            ("first_name", "Имя"),
            ("last_name", "Фамилия")
        ]

        entries = {}
        for i, (field, label) in enumerate(fields):
            ttk.Label(form_frame, text=label).grid(row=i, column=0, sticky="w", pady=2)
            entry = ttk.Entry(form_frame, width=30)
            entry.grid(row=i, column=1, sticky="ew", pady=2, padx=(5, 0))
            entries[field] = entry
        
        # Добавление кнопки "Проверить" для формирования имени пользователя
        check_btn = ttk.Button(form_frame, text="Проверить имя пользователя", command=self.check_username)
        check_btn.grid(row=len(fields), column=0, columnspan=2, pady=10)

        # Поле для отображения сформированного имени пользователя
        ttk.Label(form_frame, text="Сформированное имя:").grid(row=len(fields)+1, column=0, sticky="w", pady=2)
        self.username_display = ttk.Entry(form_frame, width=30)
        self.username_display.grid(row=len(fields)+1, column=1, sticky="ew", pady=2, padx=(5, 0))

        # Кнопка подтверждения
        confirm_btn = ttk.Button(form_frame, text="Подтвердить", command=self.confirm_changes)
        confirm_btn.grid(row=len(fields)+2, column=0, columnspan=2, pady=10)

        return entries

    def load_database_data(self):
        """Загрузка данных из демо-базы данных"""
        try:
            # Очистка предыдущих данных
            for item in self.database_tree.get_children():
                self.database_tree.delete(item)

            # Добавление новых данных
            for record in self.demo_data:
                values = (
                    record['user_id'],
                    record['login'],
                    record['email'],
                    record['proposed_client'],
                    record['proposed_ws'],
                    record['status'],
                    record['proposed_ssh_public_key'][:30] + '...' if record['proposed_ssh_public_key'] else '',
                    record['first_name'],
                    record['last_name']
                )
                self.database_tree.insert("", tk.END, values=values, tags=(record['status'],))

            # Раскраска строк по статусу
            self.database_tree.tag_configure('approved', background='#ccffcc')
            self.database_tree.tag_configure('pending', background='#ffffcc')

        except Exception as e:
            print(f"Ошибка загрузки данных из базы: {e}")
            messagebox.showerror("Ошибка", f"Не удалось загрузить данные из базы: {e}")

    def on_database_select(self, event):
        """Обработка выбора строки в таблице базы данных"""
        selection = self.database_tree.selection()
        if selection:
            item = self.database_tree.item(selection[0])
            values = item['values']

            # Заполнение формы редактирования
            self.edit_form['user_id'].delete(0, tk.END)
            self.edit_form['user_id'].insert(0, values[0])

            self.edit_form['login'].delete(0, tk.END)
            self.edit_form['login'].insert(0, values[1])

            self.edit_form['client'].delete(0, tk.END)
            self.edit_form['client'].insert(0, values[3])

            self.edit_form['workstation'].delete(0, tk.END)
            self.edit_form['workstation'].insert(0, values[4])

            self.edit_form['status'].delete(0, tk.END)
            self.edit_form['status'].insert(0, values[5])

            # Найти полный SSH ключ из демо-данных
            selected_record = None
            for record in self.demo_data:
                if record['user_id'] == int(values[0]) and record['proposed_client'] == values[3] and record['proposed_ws'] == values[4]:
                    selected_record = record
                    break
            
            full_ssh_key = selected_record['proposed_ssh_public_key'] if selected_record else ""
            self.edit_form['ssh_key'].delete(0, tk.END)
            self.edit_form['ssh_key'].insert(0, full_ssh_key)

            self.edit_form['first_name'].delete(0, tk.END)
            self.edit_form['first_name'].insert(0, values[7])

            self.edit_form['last_name'].delete(0, tk.END)
            self.edit_form['last_name'].insert(0, values[8])

    def check_username(self):
        """Проверка сформированного имени пользователя"""
        client = self.edit_form['client'].get().strip()
        workstation = self.edit_form['workstation'].get().strip()
        
        if client and workstation:
            username = f"{client}-{workstation}"
            self.username_display.delete(0, tk.END)
            self.username_display.insert(0, username)
            
            # Проверяем, существует ли пользователь в системе
            if self.user_exists_in_system(username):
                messagebox.showwarning("Предупреждение", 
                                      f"Пользователь {username} уже существует в системе!\n"
                                      f"Информация о пользователе будет отображена в правой панели.")
                self.display_system_user_info(username)
            else:
                messagebox.showinfo("Информация", f"Имя пользователя {username} доступно для использования.")
        else:
            messagebox.showwarning("Предупреждение", "Введите значения клиента и рабочего места.")

    def user_exists_in_system(self, username):
        """Проверка существования пользователя в системе"""
        try:
            pwd.getpwnam(username)
            return True
        except KeyError:
            return False

    def display_system_user_info(self, username):
        """Отображение информации о пользователе из системы"""
        info = []
        info.append(f"=== Информация о пользователе: {username} ===")
        
        try:
            user_info = pwd.getpwnam(username)
            info.append(f"UID: {user_info.pw_uid}")
            info.append(f"GID: {user_info.pw_gid}")
            info.append(f"Домашний каталог: {user_info.pw_dir}")
            info.append(f"Shell: {user_info.pw_shell}")
        except KeyError:
            info.append("Пользователь не найден в системе")
        
        # Проверка SSH ключей (в демо-режиме показываем пример)
        ssh_key_path = f"/sftp/clients/{username.split('-')[0]}/workstations/{username.split('-')[1]}/.ssh/authorized_keys"
        info.append(f"SSH ключи ({ssh_key_path}):")
        info.append("[Демо: ключ будет размещен здесь после создания пользователя]")
        
        # Проверка конфигурации SSH
        ssh_config_path = '/etc/ssh/sshd_config'
        if os.path.exists(ssh_config_path):
            with open(ssh_config_path, 'r') as f:
                config = f.read()
                if f"Match User {username}" in config:
                    # Находим блок конфигурации для этого пользователя
                    lines = config.split('\n')
                    match_start = -1
                    for i, line in enumerate(lines):
                        if f"Match User {username}" in line:
                            match_start = i
                            break
                    
                    if match_start != -1:
                        match_block = []
                        for j in range(match_start, len(lines)):
                            line = lines[j].strip()
                            if line.startswith('Match User ') and j != match_start:
                                break
                            if line == '' and j > match_start and not lines[j-1].strip().startswith('#'):
                                break
                            match_block.append(lines[j])
                        
                        info.append("Конфигурация SSH:")
                        info.extend(match_block)
                else:
                    info.append("Конфигурация SSH для пользователя не найдена")
        else:
            info.append("Файл /etc/ssh/sshd_config не найден (демо режим)")
        
        # Отображение в правой панели
        self.system_state_text.delete(1.0, tk.END)
        self.system_state_text.insert(tk.END, '\n'.join(info))

    def send_to_system(self):
        """Отправка данных в систему (создание/обновление пользователя)"""
        username = self.username_display.get()
        if not username:
            messagebox.showerror("Ошибка", "Сначала проверьте имя пользователя")
            return

        client = self.edit_form['client'].get()
        workstation = self.edit_form['workstation'].get()
        ssh_key = self.edit_form['ssh_key'].get()
        status = self.edit_form['status'].get()

        if not all([client, workstation, ssh_key]):
            messagebox.showerror("Ошибка", "Заполните все обязательные поля: клиент, рабочее место, SSH ключ")
            return

        # Выполняем создание/обновление в отдельном потоке
        thread = threading.Thread(target=self.create_or_update_user, args=(username, client, workstation, ssh_key, status))
        thread.start()

    def create_or_update_user(self, username, client, workstation, ssh_key, status):
        """Создание или обновление пользователя в системе"""
        try:
            # Создание структуры каталогов (в реальной системе)
            base_path = f"/sftp/clients/{client}/workstations/{workstation}"
            
            # Для демонстрации создаем каталоги во временной директории
            temp_base = os.path.join(tempfile.gettempdir(), 'sftp_demo', client, 'workstations', workstation)
            os.makedirs(temp_base, exist_ok=True)
            os.makedirs(os.path.join(temp_base, 'in'), exist_ok=True)
            os.makedirs(os.path.join(temp_base, 'out'), exist_ok=True)
            
            # В реальной системе:
            # os.makedirs(base_path, exist_ok=True)
            # os.makedirs(f"{base_path}/in", exist_ok=True)
            # os.makedirs(f"{base_path}/out", exist_ok=True)

            # Проверяем, существует ли пользователь в системе (в реальной системе)
            user_exists = self.user_exists_in_system(username)
            
            # Для демонстрации просто покажем сообщение
            action = "обновлён" if user_exists else "создан"
            messagebox.showinfo("Демо", f"В реальной системе пользователь {username} был бы {action}.\n\n"
                                      f"Каталог: {base_path}\n"
                                      f"Клиент: {client}\n"
                                      f"Рабочее место: {workstation}\n"
                                      f"Статус: {status}\n\n"
                                      f"(В демонстрационном режиме каталоги создаются во временной папке)")

            # В реальной системе:
            # if not user_exists:
            #     cmd = [
            #         'useradd', '--system', '--shell', '/usr/sbin/nologin',
            #         '--home-dir', base_path, username
            #     ]
            #     subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            #     
            #     # Удаление пароля
            #     subprocess.run(['passwd', '-d', username], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            # Настройка прав на каталоги (в реальной системе)
            # subprocess.run(['chown', '-R', f'root:root', base_path], check=True)
            # subprocess.run(['chmod', '755', base_path], check=True)
            # subprocess.run(['chown', '-R', f'{username}:sftp-admin', f'{base_path}/in'], check=True)
            # subprocess.run(['chown', '-R', f'{username}:sftp-admin', f'{base_path}/out'], check=True)
            # subprocess.run(['chmod', '770', f'{base_path}/in'], check=True)
            # subprocess.run(['chmod', '770', f'{base_path}/out'], check=True)

            # Настройка SSH ключа (в реальной системе)
            # ssh_dir = f"{base_path}/.ssh"
            # os.makedirs(ssh_dir, exist_ok=True)
            # authorized_keys_path = f"{ssh_dir}/authorized_keys"
            # 
            # # Проверяем, существует ли уже ключ
            # if os.path.exists(authorized_keys_path):
            #     with open(authorized_keys_path, 'r') as f:
            #         existing_key = f.read().strip()
            #     
            #     if existing_key != ssh_key.strip():
            #         # Спрашиваем пользователя о замене ключа
            #         replace = messagebox.askyesno("Замена ключа", 
            #                                      f"Для пользователя {username} уже существует SSH ключ.\n"
            #                                      f"Заменить его на новый?")
            #         if not replace:
            #             return
            # 
            # # Записываем новый ключ
            # with open(authorized_keys_path, 'w') as f:
            #     f.write(ssh_key.strip())
            # 
            # subprocess.run(['chown', '-R', f'{username}:{username}', ssh_dir], check=True)
            # subprocess.run(['chmod', '700', ssh_dir], check=True)
            # subprocess.run(['chmod', '600', authorized_keys_path], check=True)

            # Обновление конфигурации SSH (в реальной системе)
            # self.update_ssh_config(username, base_path)

            # Перезагрузка SSH сервиса (в реальной системе)
            # subprocess.run(['systemctl', 'reload', 'ssh'], check=True)

            messagebox.showinfo("Успех", f"Пользователь {username} успешно обработан (демо режим)")
            
            # Обновляем информацию в правой панели
            self.display_system_user_info(username)

        except subprocess.CalledProcessError as e:
            messagebox.showerror("Ошибка", f"Ошибка выполнения команды: {e}")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Ошибка при создании/обновлении пользователя: {e}")

    def update_ssh_config(self, username, base_path):
        """Обновление конфигурации SSH (в реальной системе)"""
        # В реальной системе это изменяет /etc/ssh/sshd_config
        pass

    def send_to_database(self):
        """Отправка данных из системы в базу данных"""
        username = self.username_display.get()
        if not username:
            messagebox.showerror("Ошибка", "Сначала проверьте имя пользователя")
            return

        # Разбор имени пользователя на client и workstation
        parts = username.split('-', 1)
        if len(parts) != 2:
            messagebox.showerror("Ошибка", "Неверный формат имени пользователя")
            return

        client, workstation = parts

        # Обновляем статус в базе данных
        status = self.edit_form['status'].get()
        if status not in ['pending', 'approved']:
            messagebox.showerror("Ошибка", "Статус должен быть 'pending' или 'approved'")
            return

        # В реальной системе обновляем базу данных
        # Для демонстрации просто покажем сообщение
        messagebox.showinfo("Демо", f"В реальной системе данные для пользователя {username} были бы обновлены в базе данных.\n\n"
                                  f"Client: {client}, Workstation: {workstation}, Status: {status}\n\n"
                                  f"Поля approved_client и approved_ws были бы обновлены в таблице workstations.")

        # Обновляем отображение
        self.load_database_data()

    def confirm_changes(self):
        """Подтверждение изменений - установка approved статуса"""
        username = self.username_display.get()
        if not username:
            messagebox.showerror("Ошибка", "Сначала проверьте имя пользователя")
            return

        # Разбор имени пользователя на client и workstation
        parts = username.split('-', 1)
        if len(parts) != 2:
            messagebox.showerror("Ошибка", "Неверный формат имени пользователя")
            return

        client, workstation = parts

        # В реальной системе обновляем статус в базе данных
        # Для демонстрации просто покажем сообщение
        messagebox.showinfo("Демо", f"В реальной системе статус пользователя {username} был бы изменен на 'approved'.\n\n"
                                  f"Записи в таблице workstations с proposed_client={client} и proposed_ws={workstation}\n"
                                  f"были бы обновлены с полями approved_client, approved_ws и status.")

        # Обновляем отображение
        self.load_database_data()
        
        # Обновляем информацию в системе
        self.send_to_system()

    def create_sftp_admin_group(self):
        """Создание группы sftp-admin"""
        try:
            # Проверяем, существует ли группа
            try:
                grp.getgrnam('sftp-admin')
                print("Группа sftp-admin уже существует")
            except KeyError:
                # В реальной системе создаем группу
                print("В реальной системе была бы создана группа sftp-admin")
                # subprocess.run(['groupadd', 'sftp-admin'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            print(f"Ошибка при работе с группой sftp-admin: {e}")

    def refresh_system_state(self):
        """Обновление состояния системы"""
        # Пока просто очищаем поле
        self.system_state_text.delete(1.0, tk.END)
        self.system_state_text.insert(tk.END, "Состояние системы обновлено. Выберите пользователя в левой панели или используйте кнопки синхронизации.")

if __name__ == "__main__":
    root = tk.Tk()
    app = SFTPUserManager(root)
    root.mainloop()