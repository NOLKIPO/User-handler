# Пример конфигурации SSH после работы приложения

После создания SFTP-пользователей с помощью приложения, файл `/etc/ssh/sshd_config` будет содержать примерно следующие блоки для каждого пользователя:

```
# SFTP-доступ для пользователя client1-ws1
Match User client1-ws1
    ChrootDirectory /sftp/clients/client1/workstations/ws1
    ForceCommand internal-sftp
    AllowTcpForwarding no
    X11Forwarding no
    PermitTunnel no
    PermitTTY no
    PasswordAuthentication no

# SFTP-доступ для пользователя client2-ws2
Match User client2-ws2
    ChrootDirectory /sftp/clients/client2/workstations/ws2
    ForceCommand internal-sftp
    AllowTcpForwarding no
    X11Forwarding no
    PermitTunnel no
    PermitTTY no
    PasswordAuthentication no
```

## Структура каталогов

После работы приложения будет создана следующая структура каталогов:

```
/sftp/
└── clients/
    ├── client1/
    │   └── workstations/
    │       └── ws1/
    │           ├── in/
    │           │   └── (доступно для чтения/записи пользователю client1-ws1 и группе sftp-admin)
    │           ├── out/
    │           │   └── (доступно для чтения/записи пользователю client1-ws1 и группе sftp-admin)
    │           └── .ssh/
    │               └── authorized_keys (содержит SSH-ключ пользователя)
    └── client2/
        └── workstations/
            └── ws2/
                ├── in/
                ├── out/
                └── .ssh/
                    └── authorized_keys
```

## Права доступа

- Корневой каталог рабочего места: `chown root:root`, `chmod 755`
- Каталоги in/out: `chown {username}:sftp-admin`, `chmod 770`
- Каталог .ssh: `chown {username}:{username}`, `chmod 700`
- Файл authorized_keys: `chown {username}:{username}`, `chmod 600`

## Группа sftp-admin

Группа `sftp-admin` создается автоматически при первом запуске приложения и имеет доступ ко всем каталогам пользователей для административных целей. Это позволяет администратору обрабатывать файлы во всех пользовательских каталогах без необходимости переключения пользователей.