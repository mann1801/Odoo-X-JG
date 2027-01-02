# Odoo X JG

| Folder | What it is |
|---|---|
| `backend/` | Our Odoo 20 Community modules, plus a Docker setup to run them |
| `frontend/` | React app (Vite, JavaScript) |
| `docs/design/` | Pictures of the screens we are building |
| `docs/TABLES.md` | How the database tables are connected |
| `docs/API.md` | The backend APIs, for React |

Everyone must use **Odoo 20 Community**. You can run it with or without Docker. The module code is
the same either way.

## Shared server on the Mac
One Mac runs Odoo and the database for the whole team. Join the same Wi-Fi as the Mac. You don't need
to install Odoo or Docker to use it. Ask the Mac's owner for its IP address and your two logins.

| To see | Use | Login |
|---|---|---|
| Odoo | `http://MAC_IP:8069` in a browser | Your Odoo user |
| Tables | pgAdmin: host `MAC_IP`, port `5433`, maintenance database `hackathon` | Your database login (view only) |

In pgAdmin, a few tables that hold passwords and keys say "permission denied". That is expected. For
`res_users`, pick columns: `SELECT id, login, active FROM res_users`. Change data in Odoo, not pgAdmin.

Your code reaches the shared server after it is merged into `dev` and the Mac's owner runs:

```bash
cd ~/odoo-server && git pull
npm --prefix frontend ci && npm --prefix frontend run build
cd backend && ./update.sh pashumitra
```

For a change in `frontend/` only, skip the last line: Odoo shows the new build after a refresh.

Odoo is offline for a short time during an update, so tell the team first.

### For the Mac's owner
The server runs from its own clone in `~/odoo-server`, on the `dev` branch. Don't write code there.
Its settings are in `backend/.env`, which Git ignores:

| Setting | Meaning |
|---|---|
| `ODOO_BIND=0.0.0.0` | Other computers can open Odoo |
| `DB_BIND=0.0.0.0` | Other computers can connect with pgAdmin |
| `ODOO_DB_PASSWORD` | Password of the main `odoo` database login. Set a strong one before using `DB_BIND` |

To also run a private copy from another clone, put `COMPOSE_PROJECT_NAME=odoo-mine`, `ODOO_PORT=8070`
and `DB_PORT=5435` in that clone's `backend/.env`. Without them it takes over the shared server.

Back up before big updates. Run this in `~/odoo-server/backend`:

```bash
docker compose exec -T db pg_dump -U odoo -Fc hackathon > ~/odoo-backups/hackathon.dump
docker compose exec -T odoo tar -C /var/lib/odoo -cf - filestore > ~/odoo-backups/filestore.tar
```

Never run `docker compose down -v` there. It deletes the database.

## Setup with Docker
1. Install Git and Docker Desktop, then open Docker Desktop.
2. Get the code and start Odoo. On Windows, use Git Bash.

```bash
git clone https://github.com/mann1801/Odoo-X-JG.git
cd Odoo-X-JG/backend
./start.sh
```

3. Open http://localhost:8069. The first login is Odoo's default: `admin` / `admin`.
   This is for local development only. Change it before putting Odoo anywhere public.

A setup on your own laptop has its own database. Git shares code, not data. Put sample data everyone
needs in the module's `demo/` folder. To work on the same records as the team, use the shared server.

## Setup without Docker: Windows
1. Install Odoo 20 Community from https://www.odoo.com/page/download.
2. Clone the repo to a simple place. Odoo may not be allowed to read files in your user folder.

```bash
git clone https://github.com/mann1801/Odoo-X-JG.git C:/odoo-project
```

3. Open Notepad as administrator, then open `odoo.conf` from the Odoo install folder, usually
   `C:\Program Files\Odoo 20...\server`.
4. At the end of the `addons_path` line, add a comma and our folder: `,C:\odoo-project\backend\addons`
5. Open the Windows **Services** app and restart the Odoo service.
6. Open http://localhost:8069 and create a database. Tick **Demo data** to get our sample records.

## Setup without Docker: Mac
You need Git, Python 3.12 and PostgreSQL 16 or newer, with a PostgreSQL user named like your Mac
user that can create databases. Run these in the folder where you keep projects:

```bash
git clone https://github.com/mann1801/Odoo-X-JG.git
git clone --depth 1 --branch 20.0 https://github.com/odoo/odoo.git odoo20
python3.12 -m venv odoo20/.venv
odoo20/.venv/bin/pip install setuptools wheel
odoo20/.venv/bin/pip install -r odoo20/requirements.txt
```

Start Odoo, then open http://localhost:8069:

```bash
odoo20/.venv/bin/python odoo20/odoo-bin --addons-path=odoo20/addons,Odoo-X-JG/backend/addons --db_host=localhost -d hackathon --with-demo
```

## Using our module without Docker
| When | What to do |
|---|---|
| First time | Restart Odoo, turn on developer mode, go to **Apps > Update Apps List**, then find the module and click **Activate** |
| After every `git pull` | Restart Odoo, then click **Upgrade** on the module in **Apps** |

To restart Odoo on Windows, use the **Services** app. On a Mac, press `Ctrl + C` and run the start
command again. The `.sh` scripts and `backend/config/odoo.conf` only work with Docker.

Until `backend/addons/` has a module in it, Odoo logs `invalid addons directory ... skipped`. That is
normal.

## Daily commands (Docker)
Run these inside `backend/`.

| Task | Command |
|---|---|
| Start | `./start.sh` |
| Install or update a module | `./update.sh module_name` |
| Run a module's tests | `./test.sh module_name` |
| See errors | `docker compose logs odoo --tail 50` |
| Stop (keeps your data) | `docker compose stop` |

Our modules go in `backend/addons/`, one folder per module.

If port 8069 or 5433 is already used, pick others: `ODOO_PORT=8070 DB_PORT=5435 ./start.sh`.
Use the same settings with `./update.sh` and `./test.sh`.

## Frontend (React)
You need [Node.js](https://nodejs.org) 22.12 or newer. Run this in the `Odoo-X-JG` folder:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The page updates when you save a file.

Each screen has its own file, so we don't edit the same one:

| Screen | File in `frontend/src/pages/` | Picture in `docs/design/` |
|---|---|---|
| Enquiries | `Enquiries.jsx` | `1-enquiries.png` |
| Bookings | `Bookings.jsx` | - |
| Appointments | `Appointments.jsx` | `2-appointments.png` |
| Vet visit | `Visit.jsx` | `3-vet-visit.png` |
| Boarding | `Boarding.jsx` | `4-boarding.png` |
| Bills | `Bills.jsx` (list), `Bill.jsx` (one bill) | `5-bill.png` |
| Dashboard | `Dashboard.jsx` | `6-dashboard.png` |
| Stock | `Stock.jsx` | - |
| Pets and owners | `Pets.jsx` | `pets.png` |
| Health card | `HealthCard.jsx` | `health-card.png` |

The menu, page links, colors, buttons, forms and tables are ready. See them all at
http://localhost:5173/#/styles and copy from `src/pages/Styles.jsx`. If a screen needs its own styles,
put them in a CSS file next to it. Tell the team before changing `index.css` or `components/`.

| Task | Command |
|---|---|
| Check the code for mistakes | `npm run lint` |
| Build the app into our Odoo module | `npm run build` |

### See it inside Odoo
Run `npm run build`, then install the module once with `./update.sh pashumitra` in `backend/` (or from
**Apps** without Docker). Go to http://localhost:8069/pashumitra and log in with your Odoo user. Each user needs a
clinic role: a manager sets it in Odoo, in **Settings > Users**. The role also adds the clinic's company to the user.

**Vets, groomers and caretakers** get their login from the manager: **PashuMitra Clinic > Setup > Clinic Staff > Set
Login**. Type an email and a password. The login gets the person's clinic role and is linked to them, so a vet sees
their own patients. Use the same button to change the password. Odoo may ask for the manager's own password first.

**Pet parents** have their own screens at the same address. The front desk opens **Pets and owners**, chooses a pet,
clicks **Give pet parent a login** and shares the link. The parent chooses a password there, and later logs in with
their phone number. The link starts with the address you opened, so for a parent's phone use the Mac's address, not
`localhost`.

After later changes, run `npm run build` and refresh. Git ignores the built files.

### Connect to Odoo
In development, calls to `/web/...`, `/json/...` and `/pashumitra/...` are sent to Odoo at `http://localhost:8069`. To use
the shared server instead, create `frontend/.env.local` with the line below and restart `npm run dev`:

```
ODOO_URL=http://MAC_IP:8069
```

Write paths like `/web/...` in React code, without the server's address. Run `npm install` again after
a `git pull` that changes `package.json`.

## Working as a team
1. Get the latest code: `git switch main && git pull`
2. Make your own branch: `git switch -c feature/short-name`
3. Save your work: `git add .` then `git commit -m "Say what you changed"`
4. Share it: `git push -u origin feature/short-name`, then open a pull request on GitHub.
5. After pulling a teammate's code, run `./update.sh module_name`, or click **Upgrade** in **Apps**
   if you don't use Docker.

Keep changes small in files everyone edits: `__manifest__.py`, `models/__init__.py`,
`security/ir.access.csv` and the menus file.
