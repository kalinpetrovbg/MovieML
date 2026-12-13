# Automatic deployment

MovieML runs on EC2 at https://movieml.kalin-petrov.com. A systemd timer checks the public GitHub API and deploys an exact production commit only after successful push CI. No GitHub secrets, SSH keys, inbound connections or paid runners are required. Frontend and documentation changes do not restart MovieML; compatible backend changes restart only movieml.service. Health-check failures attempt a code rollback. Model, catalog, schema and dependency updates deliberately require manual review and migration, protecting the small shared EC2 host and its existing model and database.

## Install on EC2

```bash
cd ~/MovieML
git pull --ff-only origin production
install -d -m 700 ~/.local/bin
install -m 700 scripts/deploy-ec2.sh ~/.local/bin/movieml-deploy
sudo install -m 644 deploy/movieml-deploy.service /etc/systemd/system/
sudo install -m 644 deploy/movieml-deploy.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now movieml-deploy.timer
sudo systemctl start movieml-deploy.service
sudo journalctl -u movieml-deploy.service -n 30 --no-pager
```

The initial git pull is manual; verify the CI run before installing. ec2-user must already have noninteractive permission to restart movieml.service. The timer polls every five minutes after the previous run. A failed or pending CI leaves the current service unchanged. API rate limiting or connectivity errors also leave it unchanged. To retry a failed health check after investigation, remove ~/.movieml-deploy-failed. To pause automation, disable and stop movieml-deploy.timer. Update the installed deployment script manually when policy changes. Back up the database separately. Do not run deployment concurrently with manual migration or training.

Manual updates are required when dependencies, model or data files change; review CI, back up database/model and train as needed before restarting. The script does not attempt to modify or migrate persistent data.
