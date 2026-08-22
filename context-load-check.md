Project context — A CLI that reads events.csv and collapses repeated log events into a counted summary CSV. Synthetic data, single-author    
hobby project.

Conventions — Code in src/, tests in tests/, data in data/. Python 3.11. No new top-level files outside those folders.

Utilities to prefer — Standard library only (csv, argparse); ruff for linting. No pandas or third-party CSV libs unless explicitly asked.

Escalation gates — Ask before adding any third-party dependency. Never overwrite spec.md once signed off. Synthetic data only.