# WebSocket protocol

Сообщения UTF-8 JSON, максимум 1 MiB. Каждое сообщение содержит `type`; request/response содержит `request_id`. Клиент аутентифицируется заголовком `Authorization: Bearer <token>`, затем посылает `register` с `arguments` из модели `ClientInfo`.

Запрос Gateway клиенту: `{type:"request", request_id, computer_id, tool, arguments}`. Ответ клиента: `{type:"response", request_id, computer_id, success, result}` или `error`. Heartbeat/WebSocket ping поддерживает связь. Bridge использует тот же token и отправляет `request` без computer_id; Gateway исполняет локальные list/info операции или маршрутизирует остальные.

Повторная доставка запроса намеренно не производится, чтобы не повторять side effects. Таймаут завершает ожидание Gateway, но удалённая команда может продолжиться. Протокол stream_chunk зарезервирован; в текущей версии результаты выдаются через start_process/read_process_output.
