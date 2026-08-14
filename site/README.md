# LIONIX HRMS

Enterprise HRMS dashboard suite — attendance, leave, payroll, recruitment, assessments, projects & tasks, meetings, chat, announcements, and more.

## Tech Stack

- **Backend:** Node.js, Express, PostgreSQL (Neon)
- **Auth:** JWT + bcrypt
- **Frontend:** Vanilla HTML/CSS/JS (no build step)

## Setup

1. Install dependencies:

```bash
npm install
```

2. Create `.env` with your PostgreSQL connection string:

```
DATABASE_URL=postgresql://user:password@host/db?sslmode=require
JWT_SECRET=your_secret_key
PORT=3000
```

3. Initialize the database:

```bash
psql $DATABASE_URL -f schema.sql
```

4. Start the server:

```bash
npm start
```

App runs at `http://localhost:3000` (login at `/login.html`).

## Seed Data

`seed.sql` creates demo users for every role (admin, hr_manager, hr_support, project_manager, team_leader, employee, bizdev, client) with the password `Lionix@123`.

## Scripts

| Command | Description |
|---|---|
| `npm start` | Run server |
| `npm run dev` | Run with auto-restart (`node --watch`) |
