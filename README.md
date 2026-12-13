# LocalMCP-Gateway

Локальный шлюз управления компьютерами для AI-агентов через MCP. Клиенты подключаются к Gateway по постоянному WebSocket-соединению; отдельный MCP Bridge работает по `stdio`. Интернет и облачный аккаунт не требуются.

## Компоненты

- **Gateway** хранит активные подключения, проверяет bearer-токены и маршрутизирует запросы.
- **Client/Worker** запускает инструменты от имени текущего пользователя компьютера.
- **MCP Bridge** предоставляет инструменты MCP через официальный Python SDK v2 и stdio.

Минимально реализованы регистрация нескольких клиентов, request/response correlation, heartbeat WebSocket, переподключение с exponential backoff, async процессы с ограниченным буфером stdout/stderr и чтением по смещению, файловые операции, поиск имён, системная информация и Git status/diff/log.

## Установка

Нужен Python 3.11+.

```powershell
cd LocalMCP-Gateway
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
```

Linux: `python3 -m venv .venv && . .venv/bin/activate && python -m pip install -e '.[test]'`.

## Запуск

В локальной машине:

```bash
python -m localmcp gateway --host 0.0.0.0 --port 8765
```

Токен необязателен. Для клиента без конфигурации укажите IP Gateway параметром:

```powershell
python -m localmcp client --host 192.168.1.100 --port 8765
```

Имя клиента и ID по умолчанию берутся из hostname компьютера. При желании можно задать их параметрами `--name` и `--id`. Для одноразовой настройки сохраните адрес и необязательные значения в пользовательский YAML:

```powershell
python -m localmcp setup-client --host 192.168.1.100 --port 8765 --name Desktop
python -m localmcp client
```

По умолчанию файл сохраняется в `~/.localmcp/client.yaml`; затем клиент запускается без повторного ввода IP/порта. Можно указать `--config` для своего пути. Для защиты токен можно задать на Gateway и клиенте через `LOCALMCP_TOKEN`, либо сохранить при настройке с `--token`. Если токен используется, он должен совпадать на обеих сторонах. TLS также необязателен; без TLS Gateway выводит предупреждение, соединение идёт открытым `ws://`. Ограничьте порт брандмауэром локальной сетью и не публикуйте его в Интернет.

Linux запускает клиента так же: `python -m localmcp client --host 192.168.1.100 --port 8765`.

### Автоустановка клиента

В корне репозитория есть `start.sh` для Linux и `start.ps1` для Windows. Скрипты создают `.venv`, устанавливают проект с зависимостями и передают остальные аргументы команде клиента. Флаг `--optimal` включает установку wheel-пакетов с `pip --prefer-binary`.

```bash
./start.sh --optimal --host 192.168.1.100 --port 8765
```

```powershell
.\start.ps1 --optimal --host 192.168.1.100 --port 8765
```

Укажите `--token <секрет>` или передайте `LOCALMCP_TOKEN` через окружение при включённой аутентификации. Дополнительные аргументы, например `--name`, `--id` и `--config`, также передаются клиенту.

## Codex

Запустите Gateway отдельно. MCP Bridge запускается приложением-хостом как subprocess. Пример записи MCP конфигурации Codex (путь и переменная окружения — адаптируйте под свой компьютер):

```toml
[mcp_servers.localmcp]
command = "python"
args = ["-m", "localmcp", "mcp", "--server", "ws://127.0.0.1:8765"]

[mcp_servers.localmcp.env]
LOCALMCP_TOKEN = "<тот-же-токен>"
```

Убедитесь, что Python-окружение с установленным проектом доступно команде `python`. Bridge не пишет баннеры в stdout; диагностические сообщения идут в stderr.

## Инструменты MCP

Реализованы `list_computers`, `get_computer_info`, `execute_command`, `start_process`, `read_process_output`, `interact_with_process`, `terminate_process`, `list_sessions`, операции `read_file`, `write_file`, `edit_block`, `list_directory`, `create_directory`, `get_file_info`, `search_files`, `get_system_info`, `list_processes`, `git_status`, `git_diff`, `git_log`.

Worker поддерживает также `read_multiple_files`, `move_file`, `copy_file`, `delete_file` (требует явного разрешения), `get_cpu_info`, `get_memory_info`, `get_disk_info`, `get_network_info`, `get_shells`, `get_recent_tool_calls`. Чтобы добавить инструмент: реализуйте ветку в `client/dispatcher.py`, затем добавьте типизированный `@mcp.tool()` в `mcp/tools.py`.

## Безопасность и ограничения

Команды выполняются с правами пользователя Worker. Можно включить `read_only`, ограничить пути через `allowed_directories`, а инструменты — через `enabled_tools`. Удаление по умолчанию выключено. Для команд используются выбранная shell-оболочка и `asyncio.create_subprocess_exec`; shell синтаксис является намеренно исполняемым пользовательским вводом.

Вывод процесса ограничен размером буфера на клиенте; offset относится к байтам, старые данные могут вытесняться (ответ сообщает `truncated`). Потоковый процесс запускается немедленно и опрашивается отдельным инструментом. Сейчас интерактивные процессы используют stdin/stdout pipes, а не PTY/ConPTY: TUI, управление терминальным размером и полноценный Ctrl+C могут не работать. Gateway пока держит реестр и корреляцию в памяти; после перезапуска Worker переподключается, но старые процессы/сессии не восстанавливаются гарантированно. TLS настраивается через собственные сертификаты.

Поиск сейчас охватывает имена файлов по подстроке; regex и содержимое файлов пока не реализованы. Извлечение PDF, создание PDF и полные search jobs, shutdown/config/usage API также не реализованы.

## Диагностика

- `invalid bearer token`: проверьте одинаковое значение `LOCALMCP_TOKEN`.
- `computer is offline or unknown`: проверьте `computer.id`, адрес и регистрацию Worker.
- Ошибка команды: MCP возвращает исходные stderr, exit code и сообщение инструмента.
- Для логов выставьте `logging.level: DEBUG` в YAML.

## Проверка

`python -m pytest` запускает автоматические тесты. Набор включает протокол, файловые операции, async процессы, маршрутизацию и интеграционное подключение Worker через локальный Gateway.
