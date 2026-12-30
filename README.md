# Al-Badr IMS — Inventory & Financial Management System

A bilingual (**Arabic / English**) **Django & PostgreSQL** inventory, sales, purchasing, and financial management system designed for chemical store operations and deployed on **Vercel** with **Neon PostgreSQL**.

---

## Key Features

- **Modular 9-App Architecture:**
  - ccounts — Authentication and role-based access control (permissions.py & ole_flags context processor)
  - inventory — Product catalog, measurement units, and real-time stock management
  - partners — Customer and supplier profiles and ledgers
  - purchases & sales — End-to-end purchase and sales invoicing workflows
  - quotations — Customer quotation generation and tracking
  - payments — Customer payments, debt tracking, and multi-invoice payment allocation
  - money — Treasury/cash movement tracking and operational expenses
  - eports — Inventory and financial summaries with printable PDF exports
- **RTL Arabic & English Localization (i18n):** Full Django LocaleMiddleware support with Arabic (.po/.mo) and English interfaces.
- **Arabic/English PDF Invoices & Reports:** Generated server-side with **ReportLab**, **arabic-reshaper**, and **python-bidi** for accurate RTL Arabic text rendering.
- **Production-Ready Deployment:** Configured for **Vercel** serverless deployment with **Neon PostgreSQL**, **WhiteNoise** compressed static files, and environment-driven security settings (python-dotenv).

---

## Tech Stack

- **Backend:** Python, Django 6
- **Database:** PostgreSQL (psycopg2-binary, Neon)
- **PDF Generation:** ReportLab, rabic-reshaper, python-bidi, Pillow
- **Static & Hosting:** WhiteNoise, Vercel

---

## Local Setup

1. **Clone the repository:**
   `ash
   git clone https://github.com/lotfy1654/al-badr-ims.git
   cd al-badr-ims
   `

2. **Create and activate a virtual environment:**
   `ash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # macOS / Linux
   source venv/bin/activate
   `

3. **Install dependencies:**
   `ash
   pip install -r requirements.txt
   `

4. **Configure environment variables:**
   Copy .env.example to .env and set your SECRET_KEY and DATABASE_URL (PostgreSQL).

5. **Run migrations and start the server:**
   `ash
   python manage.py migrate
   python manage.py createsuperuser
   python manage.py runserver
   `

---

## Author

**Lotfy Mohamed** — Full Stack Developer (React.js, Next.js & Django)  
Portfolio: [lotfymohamed.com](https://lotfymohamed.com) · LinkedIn: [linkedin.com/in/lotfy1654](https://www.linkedin.com/in/lotfy1654)