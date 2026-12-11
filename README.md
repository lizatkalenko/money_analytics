# Paylist
*програма, яка допомагає планувати обов'язкові витрати на наступний місяць та краще контролювати вільні гроші*
---

## Можливості застосунку
Додавання платежів — збереження назви, категорії, суми, дати та статусу платежу.

Перегляд платежів — відображення всіх збережених записів.

Пошук і фільтрація — пошук платежів за категорією та статусом.

Редагування платежів — зміна назви, категорії, суми, дати, статусу за номером запису або ж видалення.

Формування звітів — розрахунок загальної суми витрат, сплачених і несплачених сум, а також розподілу витрат за категоріями.

---

## Запуск через cli.py
### Додавання платежу
```python3 cli.py add "НАЗВА" "КАТЕГОРІЯ" СУМА ДАТА СТАТУС```

### Перегляд усіх платежів
```python3 cli.py list```

### Пошук платежів
Пошук за категорією:
```python3 cli.py find "КАТЕГОРІЯ"```

Пошук за категорією та статусом:
```python3 cli.py find "КАТЕГОРІЯ" "СТАТУС"```

*Якщо параметри пошуку не вказані, програма відображає всі платежі, що відповідають заданим умовам.*

### Редагування платежу
```python3 cli.py edit НОМЕР ПОЛЕ НОВЕ_ЗНАЧЕННЯ```

*Номер платежу можна переглянути за допомогою команди list. Редагувати можна такі поля: назва, категорія, сума, дата, статус.*

### Формування звіту
Звіт за всіма платежами:
```python3 cli.py report```

Звіт за конкретний місяць:
```python3 cli.py report 2026-12```

*У звіті можна переглянути загальну суму обовʼязкових платежів, суму сплачених і несплачених платежів та розподіл витрат за категоріями.*

---
## Запуск через app.py

```python app.py```
API відкривається за адресою http://127.0.0.1:5000.

### Додати запис
```bash 
curl -i -X POST http://127.0.0.1:5000/payments \
-H "Content-Type: application/json" \
-d '{"name": "ліки", "category": "здоровʼя", "amount": 250, "due_date": "2026-12-15", "status": "заплановано"}
```

### Редагування запису
```bash
curl -i -X PUT http://127.0.0.1:5000/payments/1 \
  -H "Content-Type: application/json" \
  -d '{"amount": 300}' 
```

### Перегляд записів
```bash
curl -i http://127.0.0.1:5000/payments
curl -i "http://127.0.0.1:5000/payments?category=їжа"
```
### Видалення записів
```curl -i -X DELETE http://127.0.0.1:5000/payments/1```

### Отримання звіту
```url -i http://127.0.0.1:5000/report```

### Формат даних
data.db — один запис: назва платежу; категорія; сума; дата платежу (РРРР-ММ-ДД); статус оплати.

**Перевірити стан сервісу (Healthcheck):**
```bash
curl -i [http://127.0.0.1:5000/health](http://127.0.0.1:5000/health)
```

---
## Розгортання
### Docker + GitHub Actions

Проєкт працює в Docker-контейнері (`Dockerfile` на базі `python:3.12-slim`) і запускається через `compose.yaml`.

База даних SQLite лежить на сервері у папці `./data/data.db` і підключається в контейнер як том (`/data`), тому під час перезапуску чи оновлення контейнера дані зберігаються. Щоденний бекап через `cron` робить копію саме з `data/data.db`.

Клонування і запуск:
```bash
git clone [https://github.com/lizatkalenko/money_analytics.git](https://github.com/lizatkalenko/money_analytics.git)
cd money_analytics
docker compose up -d --build
```

Перевірка контейнера та логів:
```bash
docker compose ps
docker compose logs -f
```

### Автоматичний деплой (GitHub Actions)
Після кожного `push` у гілку `main` спрацьовує сценарій `.github/workflows/ci.yml`:
1. **`test`** — встановлює залежності з `requirements.txt` і запускає `pytest -v` (перевіряє роботу API та `/health`).
2. **`deploy`** — запускається тільки якщо тести пройшли успішно (`needs: test`). Підключається до сервера по SSH, підтягує новий код (`git pull`) і перезбирає контейнер (`docker compose up -d --build`).

### Налаштування Nginx
``` bash 
sudo cp deploy/nginx.conf /etc/nginx/sites-available/myproject
sudo ln -s /etc/nginx/sites-available/myproject /etc/nginx/sites-enabled/
sudo rm /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx
```

### Отримання HTTPS-сертифіката
``` bash 
sudo snap install --classic certbot
sudo ln -s /snap/bin/certbot /usr/local/bin/certbot
sudo certbot --nginx -d api.paylist.pp.ua
sudo certbot renew --dry-run
```

### Моніторинг і перевірка API
* Для перевірки стану сервісу є ендпоінт `GET /health` (повертає `{"status": "ok"}`, кешування в Cloudflare для нього вимкнено).
* Сервіс **UptimeRobot** перевіряє `https://api.paylist.pp.ua/health` кожні 5 хвилин і надсилає сповіщення, якщо сайт стає недоступним.

Перевірка роботи API:
```bash
curl -i [https://api.paylist.pp.ua/payments](https://api.paylist.pp.ua/payments)
```
Сайт відкривається за посиланням: https://paylist.pp.ua.

---
### Розгортання через venv та systemd (Не актуально)

<details>
<summary>Переглянути</summary>

#### Підготовка середовища
cd ~
``` bash
git clone https://github.com/lizatkalenko/money_analytics.git
cd money_analytics
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install gunicorn
pip freeze > requirements.txt
```

### Запуск Gunicorn
```gunicorn -w 2 -b 127.0.0.1:8000 app:app```

### Налаштування автоматичного запуску через systemd
``` bash 
sudo cp deploy/myproject.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now myproject
sudo systemctl status myproject
```
</details>


---
## Безпека Paylist

| Загроза | Перевірка | Результат | Захист |
|---|---|---|---|
| **SQL-ін’єкція** | Передано тестовий SQL-текст `'; DROP TABLE items; --` через поле категорії платежу. | API продовжив повертати платежі, а тестовий рядок зберігся як звичайне значення. | Параметризовані SQL-запити (`?`) обробляють введення як дані. |
| **XSS у фронтенді** | Створено тестовий платіж із рядком `<img src=x onerror=alert(1)>` у назві. | У вебінтерфейсі рядок відобразився як текст; JavaScript не виконався. | Користувацькі значення вставляються в DOM через `textContent`, а не як HTML. |
| **Зайвий вхід на сервер** | Перевірено конфігурацію SSH і виконано спроби входу без відповідного ключа. | Вхід завершився помилкою `Permission denied (publickey)`. Параметри `PermitRootLogin` і `PasswordAuthentication` мають значення `no`. | Заборонено вхід під `root` та автентифікацію за паролем; використовується автентифікація за ключем. |
| **Обхід Cloudflare** | Виконано прямий HTTPS-запит до IP сервера `136.71.187.45`. | З’єднання не встановилося протягом 5 секунд. | UFW забороняє вхідні з’єднання за замовчуванням; порти 80 і 443 дозволені лише для IP-діапазонів Cloudflare. |
| **Флуд** | Виконано 100 POST-запитів до `/payments`. | Отримано відповіді `201 Created` і `429 Too Many Requests`. Після тесту видалено 39 тестових платежів. | У Cloudflare налаштовано обмеження — 20 запитів за 10 секунд. |
| **Видалення даних сторонніми** | Перевірено адміністративні маршрути без токена та з токеном через Tailscale. | Публічний запит без авторизації отримав `403 Forbidden`. Запит із дійсним токеном через Tailscale успішно видалив платіж. | Nginx обмежує доступ до `/admin/` через `allow 100.64.0.0/10` і `deny all`; Flask додатково перевіряє токен у заголовку `X-Admin-Token`. |
| **Секрети в Git** | Перевірено історію Git на згадки токенів, права доступу до `.env` і налаштування `.gitignore`. | Збігів за словом `token` не знайдено. Файл `.env` має права `600` і виключений із Git. | `.gitignore` виключає `.env` і файли `*.db`. |
| **Втрата даних** | Робочу базу даних відновлено з резервної копії `data-before-rate-test.db`. | `PRAGMA integrity_check` повернув `ok`; після відновлення в таблиці `payments` були початкові записи. | Налаштовано щоденне резервне копіювання SQLite через `cron` із використанням `.backup`. |
| **Відкриті порти** | Виконано сканування сервера за допомогою `nmap`. | Відкритий порт `22/tcp` (SSH); ще 999 стандартних TCP-портів мають стан `filtered`. | UFW обмежує вхідні з’єднання; вебпорти доступні лише для IP-діапазонів Cloudflare. |
| **Застарілі пакети** | Перевірено список доступних оновлень пакетів і виконано `sudo apt upgrade`. | Виявлено 4 пакети з доступними оновленнями і виконано оновлення. |  `unattended-upgrades` має статуси `enabled` і `active (running)`. |