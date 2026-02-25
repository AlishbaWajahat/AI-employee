module.exports = {
  apps: [
    {
      name: "file-watcher",
      script: ".venv/bin/python",
      args: "-m watchers.filesystem_watcher",
      cwd: __dirname,
      autorestart: true,
      watch: false,
      max_restarts: 10,
      restart_delay: 5000,
      env: {
        PYTHONUNBUFFERED: "1",
      },
      log_date_format: "YYYY-MM-DD HH:mm:ss",
      error_file: "logs/pm2/file-watcher-error.log",
      out_file: "logs/pm2/file-watcher-out.log",
      merge_logs: true,
    },
    {
      name: "orchestrator",
      script: ".venv/bin/python",
      args: "-m watchers.orchestrator",
      cwd: __dirname,
      autorestart: true,
      watch: false,
      max_restarts: 10,
      restart_delay: 5000,
      env: {
        PYTHONUNBUFFERED: "1",
      },
      log_date_format: "YYYY-MM-DD HH:mm:ss",
      error_file: "logs/pm2/orchestrator-error.log",
      out_file: "logs/pm2/orchestrator-out.log",
      merge_logs: true,
    },
  ],
};
