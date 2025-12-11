import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import psycopg2
from psycopg2.extras import RealDictCursor
import subprocess
import os
import pwd
import grp
from dotenv import load_dotenv
import threading
import json
from datetime import datetime

# Загрузка переменных окружения
load_dotenv()

class SFTPUserManager:
    def __init__(self, root):
        self.root = root
        self.root.title("Управление SFTP пользователями")
        self.root.geometry("1400x800")

        # Подключение к базе данных
        self.db_connection = None
        self.connect_to_db()

        # Создание интерфейса
        self.create_widgets()

        # Загрузка данных
        self.load_database_data()
        
        # Создание группы sftp-admin при запуске
        self.create_sftp_admin_group()

    def connect_to_db(self):
        """Подключение к базе данных PostgreSQL"""
        try:
            self.db_connection = psycopg2.connect(
                host=os.getenv('PGHOST', 'localhost'),
                port=os.getenv('PGPORT', 5432),
                database=os.getenv('PGDATABASE', 'proxy_auth'),
                user=os.getenv('PGUSER', 'app_user'),
                password=os.getenv('PGPASSWORD', 'derparol812')
            )
            print("Подключение к базе данных успешно")
        except Exception as e:
            print(f"Ошибка подключения к базе данных: {e}")
            messagebox.showerror("Ошибка", f"Не удалось подключиться к базе данных: {e}")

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
        """Загрузка данных из базы данных"""
        if not self.db_connection:
            return

        try:
            with self.db_connection.cursor(cursor_factory=RealDictCursor) as cursor:
                query = """
                SELECT u.id as user_id, u.login, u.email, u.first_name, u.last_name,
                       w.proposed_client, w.proposed_ws, w.status, w.proposed_ssh_public_key,
                       w.approved_client, w.approved_ws
                FROM users u
                JOIN workstations w ON u.id = w.user_id
                ORDER BY u.id
                """
                cursor.execute(query)
                records = cursor.fetchall()

                # Очистка предыдущих данных
                for item in self.database_tree.get_children():
                    self.database_tree.delete(item)

                # Добавление новых данных
                for record in records:
                    values = (
                        record['user_id'],
                        record['login'],
                        record['email'],
                        record['proposed_client'] or '',
                        record['proposed_ws'] or '',
                        record['status'],
                        record['proposed_ssh_public_key'][:30] + '...' if record['proposed_ssh_public_key'] else '',
                        record['first_name'] or '',
                        record['last_name'] or ''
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

            # Получение полного SSH ключа из базы
            user_id = values[0]
            workstation_id = self.get_workstation_id_by_user_and_proposed(user_id, values[3], values[4])
            full_ssh_key = self.get_full_ssh_key(workstation_id) if workstation_id else ""
            
            self.edit_form['ssh_key'].delete(0, tk.END)
            self.edit_form['ssh_key'].insert(0, full_ssh_key)

            self.edit_form['first_name'].delete(0, tk.END)
            self.edit_form['first_name'].insert(0, values[7])

            self.edit_form['last_name'].delete(0, tk.END)
            self.edit_form['last_name'].insert(0, values[8])

    def get_workstation_id_by_user_and_proposed(self, user_id, proposed_client, proposed_ws):
        """Получение ID рабочей станции по user_id и proposed параметрам"""
        try:
            with self.db_connection.cursor() as cursor:
                query = """
                SELECT id FROM workstations 
                WHERE user_id = %s AND proposed_client = %s AND proposed_ws = %s
                """
                cursor.execute(query, (user_id, proposed_client, proposed_ws))
                result = cursor.fetchone()
                return result[0] if result else None
        except Exception as e:
            print(f"Ошибка получения ID рабочей станции: {e}")
            return None

    def get_full_ssh_key(self, workstation_id):
        """Получение полного SSH ключа из базы данных"""
        try:
            with self.db_connection.cursor() as cursor:
                query = "SELECT proposed_ssh_public_key FROM workstations WHERE id = %s"
                cursor.execute(query, (workstation_id,))
                result = cursor.fetchone()
                return result[0] if result else ""
        except Exception as e:
            print(f"Ошибка получения SSH ключа: {e}")
            return ""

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
        
        # Проверка SSH ключей
        ssh_key_path = f"{user_info.pw_dir}/.ssh/authorized_keys" if 'user_info' in locals() else f"/sftp/clients/{username.split('-')[0]}/workstations/{username.split('-')[1]}/.ssh/authorized_keys"
        if os.path.exists(ssh_key_path):
            with open(ssh_key_path, 'r') as f:
                keys = f.read().strip()
                info.append(f"SSH ключи ({ssh_key_path}):")
                info.append(keys)
        else:
            info.append(f"SSH ключи не найдены: {ssh_key_path}")
        
        # Проверка конфигурации SSH
        with open('/etc/ssh/sshd_config', 'r') as f:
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
                        if line == '' and j > match_start and not lines[j-1].startswith('#'):
                            break
                        match_block.append(lines[j])
                    
                    info.append("Конфигурация SSH:")
                    info.extend(match_block)
            else:
                info.append("Конфигурация SSH для пользователя не найдена")
        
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
            # Создание структуры каталогов
            base_path = f"/sftp/clients/{client}/workstations/{workstation}"
            os.makedirs(base_path, exist_ok=True)
            os.makedirs(f"{base_path}/in", exist_ok=True)
            os.makedirs(f"{base_path}/out", exist_ok=True)

            # Создание пользователя (если не существует)
            if not self.user_exists_in_system(username):
                cmd = [
                    'useradd', '--system', '--shell', '/usr/sbin/nologin',
                    '--home-dir', base_path, username
                ]
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
                # Удаление пароля
                subprocess.run(['passwd', '-d', username], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            # Настройка прав на каталоги
            subprocess.run(['chown', '-R', f'root:root', base_path], check=True)
            subprocess.run(['chmod', '755', base_path], check=True)
            subprocess.run(['chown', '-R', f'{username}:sftp-admin', f'{base_path}/in'], check=True)
            subprocess.run(['chown', '-R', f'{username}:sftp-admin', f'{base_path}/out'], check=True)
            subprocess.run(['chmod', '770', f'{base_path}/in'], check=True)
            subprocess.run(['chmod', '770', f'{base_path}/out'], check=True)

            # Настройка SSH ключа
            ssh_dir = f"{base_path}/.ssh"
            os.makedirs(ssh_dir, exist_ok=True)
            authorized_keys_path = f"{ssh_dir}/authorized_keys"

            # Проверяем, существует ли уже ключ
            if os.path.exists(authorized_keys_path):
                existing_key = ""
                with open(authorized_keys_path, 'r') as f:
                    existing_key = f.read().strip()
                
                if existing_key != ssh_key.strip():
                    # Спрашиваем пользователя о замене ключа
                    replace = messagebox.askyesno("Замена ключа", 
                                                 f"Для пользователя {username} уже существует SSH ключ.\n"
                                                 f"Заменить его на новый?")
                    if not replace:
                        return

            # Записываем новый ключ
            with open(authorized_keys_path, 'w') as f:
                f.write(ssh_key.strip())
            
            subprocess.run(['chown', '-R', f'{username}:{username}', ssh_dir], check=True)
            subprocess.run(['chmod', '700', ssh_dir], check=True)
            subprocess.run(['chmod', '600', authorized_keys_path], check=True)

            # Обновление конфигурации SSH
            self.update_ssh_config(username, base_path)

            # Перезагрузка SSH сервиса
            subprocess.run(['systemctl', 'reload', 'ssh'], check=True)

            messagebox.showinfo("Успех", f"Пользователь {username} успешно создан/обновлён в системе")
            
            # Обновляем информацию в правой панели
            self.display_system_user_info(username)

        except subprocess.CalledProcessError as e:
            messagebox.showerror("Ошибка", f"Ошибка выполнения команды: {e}")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Ошибка при создании/обновлении пользователя: {e}")

    def update_ssh_config(self, username, base_path):
        """Обновление конфигурации SSH"""
        config_path = '/etc/ssh/sshd_config'
        
        # Читаем текущую конфигурацию
        with open(config_path, 'r') as f:
            config_lines = f.readlines()

        # Проверяем, существует ли уже конфигурация для этого пользователя
        user_config_exists = False
        for i, line in enumerate(config_lines):
            if f"Match User {username}" in line:
                # Найдена старая конфигурация, удаляем её
                start_idx = i
                end_idx = i
                while end_idx < len(config_lines):
                    if end_idx > start_idx and config_lines[end_idx].strip().startswith('Match User ') and not config_lines[end_idx].strip().startswith('#'):
                        break
                    if end_idx > start_idx and config_lines[end_idx].strip() == '' and not config_lines[end_idx-1].strip().startswith('#'):
                        break
                    end_idx += 1
                
                # Удаляем старую конфигурацию
                del config_lines[start_idx:end_idx]
                break

        # Добавляем новую конфигурацию в конец файла
        new_config = [
            f"\nMatch User {username}\n",
            f"    ChrootDirectory {base_path}\n",
            f"    ForceCommand internal-sftp\n",
            f"    AllowTcpForwarding no\n",
            f"    X11Forwarding no\n",
            f"    PermitTunnel no\n",
            f"    PermitTTY no\n",
            f"    PasswordAuthentication no\n",
            f"\n"
        ]
        
        config_lines.extend(new_config)

        # Записываем обновлённую конфигурацию
        with open(config_path, 'w') as f:
            f.writelines(config_lines)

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

        try:
            with self.db_connection.cursor() as cursor:
                # Обновляем approved_client и approved_ws
                cursor.execute("""
                    UPDATE workstations 
                    SET approved_client = %s, approved_ws = %s, status = %s, updated_at = NOW()
                    WHERE proposed_client = %s AND proposed_ws = %s
                """, (client, workstation, status, client, workstation))
                
                self.db_connection.commit()
                messagebox.showinfo("Успех", f"Данные для пользователя {username} обновлены в базе данных")
                self.load_database_data()  # Обновляем отображение
        except Exception as e:
            self.db_connection.rollback()
            messagebox.showerror("Ошибка", f"Ошибка обновления данных в базе: {e}")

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

        # Устанавливаем статус approved
        try:
            with self.db_connection.cursor() as cursor:
                cursor.execute("""
                    UPDATE workstations 
                    SET approved_client = %s, approved_ws = %s, status = 'approved', updated_at = NOW()
                    WHERE proposed_client = %s AND proposed_ws = %s
                """, (client, workstation, client, workstation))
                
                self.db_connection.commit()
                messagebox.showinfo("Успех", f"Статус пользователя {username} изменен на 'approved'")
                
                # Обновляем отображение
                self.load_database_data()
                
                # Обновляем информацию в системе
                self.send_to_system()
        except Exception as e:
            self.db_connection.rollback()
            messagebox.showerror("Ошибка", f"Ошибка обновления статуса в базе: {e}")

    def create_sftp_admin_group(self):
        """Создание группы sftp-admin"""
        try:
            # Проверяем, существует ли группа
            try:
                grp.getgrnam('sftp-admin')
                print("Группа sftp-admin уже существует")
            except KeyError:
                # Создаем группу
                subprocess.run(['groupadd', 'sftp-admin'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                print("Группа sftp-admin создана")
        except subprocess.CalledProcessError as e:
            print(f"Ошибка при создании группы sftp-admin: {e}")
            messagebox.showerror("Ошибка", f"Ошибка при создании группы sftp-admin: {e}")

    def refresh_system_state(self):
        """Обновление состояния системы"""
        # Пока просто очищаем поле
        self.system_state_text.delete(1.0, tk.END)
        self.system_state_text.insert(tk.END, "Состояние системы обновлено. Выберите пользователя в левой панели или используйте кнопки синхронизации.")

if __name__ == "__main__":
    root = tk.Tk()
    app = SFTPUserManager(root)
    root.mainloop()