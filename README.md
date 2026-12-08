# Министерство цифрового досуга (PostgreSQL + Flask)

> **Учебный проект по работе с базой данных PostgreSQL.**

Веб-приложение на **Python (Flask)** и **PostgreSQL**, разработанное в рамках учебного курса по проектированию и администрированию реляционных баз данных. Вся основная бизнес-логика, аутентификация, отчётность и обработка заявок реализованы на стороне PostgreSQL через хранимые процедуры, функции и представления (`VIEW`).

## Основные возможности

### Панель администратора (`/`, `/dashboard`)
- Аутентификация и регистрация пользователей через функции БД (`fn_authenticate_user`, `fn_register_user`).
- Проверка бюджетной целостности и лимитов департаментов (`fn_check_budget_integrity`).
- Расчёт показателя безопасности департаментов (`fn_get_department_security_score`).
- Отчётность по эффективности технологических партнёров (`fn_get_partner_performance_report`).
- Индексация финансирования департамента (`pr_index_department_funding`).
- Архивирование цифровых проектов (`pr_archive_digital_project`).
- Мониторинг и продление сертификатов соответствия (`vw_project_certificates`, `pr_renew_expiring_certificates`).
- Рассмотрение и обработка заявок от технологических партнёров (`fn_get_all_partner_requests`, `fn_process_partner_request`).
- Управление паролями партнёров (`fn_set_partner_password`).

### Кабинет технологического партнёра (`/partner`, `/partner/dashboard`)
- Вход по ID компании и паролю (`fn_login_partner`).
- Просмотр закреплённых проектов, департаментов и выделенного финансирования (`fn_get_partner_dashboard`).
- Создание и отслеживание заявок администратору: дополнительное финансирование, сертификация безопасности, архивирование проекта (`pr_create_partner_request`, `fn_get_partner_requests`).

## Стек технологий
- **Backend:** Python 3, Flask 3.0
- **База данных:** PostgreSQL (`psycopg2-binary`), хранимые процедуры (`CALL`), функции (`SELECT fn_...`), представления (`VIEW`)
- **Frontend:** HTML / CSS / JavaScript (Jinja2 templates)

## Локальный запуск

1. Установите зависимости:
   ```bash
   pip install -r requirements.txt
   ```
2. Задайте параметры подключения к вашей базе PostgreSQL (см. `.env.example`):
   ```bash
   export DB_HOST=127.0.0.1
   export DB_PORT=5432
   export DB_NAME="Ministry of Digital Leisure"
   export DB_USER=postgres
   export DB_PASSWORD=your_password
   export FLASK_SECRET_KEY=your_secret_key
   ```
3. Запустите приложение:
   ```bash
   python app.py
   ```
   - Вход для администратора: `http://127.0.0.1:5000/`
   - Вход для техпартнёра: `http://127.0.0.1:5000/partner`
