# Odoo X JG

| Folder | What it is |
|---|---|
| `backend/` | Odoo 20 Community and PostgreSQL 16, run with Docker |
| `frontend/` | Empty for now. To be decided |

## First-time setup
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

## Daily commands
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
5. After pulling a teammate's code, run `./update.sh module_name`.

Keep changes small in files everyone edits: `__manifest__.py`, `models/__init__.py`,
`security/ir.access.csv` and the menus file.
