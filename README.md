# Odoo X JG

| Folder | What it is |
|---|---|
| `backend/` | Our Odoo 20 Community modules, plus a Docker setup to run them |
| `frontend/` | Empty for now. To be decided |

Everyone must use **Odoo 20 Community**. You can run it with or without Docker. The module code is
the same either way.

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

Each laptop has its own database. Git shares code, not data. Put sample data everyone needs in
the module's `demo/` folder.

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

## Working as a team
1. Get the latest code: `git switch main && git pull`
2. Make your own branch: `git switch -c feature/short-name`
3. Save your work: `git add .` then `git commit -m "Say what you changed"`
4. Share it: `git push -u origin feature/short-name`, then open a pull request on GitHub.
5. After pulling a teammate's code, run `./update.sh module_name`, or click **Upgrade** in **Apps**
   if you don't use Docker.

Keep changes small in files everyone edits: `__manifest__.py`, `models/__init__.py`,
`security/ir.access.csv` and the menus file.
