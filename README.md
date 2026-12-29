# Ansible Networking

This repository deploys the networking services of the homelab from the
published infrastructure inventory. It holds playbooks, a thin inventory and our
values. The roles come from collections.

| Service | Play | Hosts |
| --- | --- | --- |
| HAProxy and Nginx, the entry point for syslog and NetFlow | `playbooks/site.yml`, tag `haproxy` | `haproxy_group` |
| Traefik, the HTTPS entrances, and keepalived, their shared address | `playbooks/site.yml`, tag `traefik` | `traefik_group`, one at a time |
| Technitium, the name service: servers, zone and records | `playbooks/site.yml`, tag `technitium_dns` | `technitium_dns_group` |
| Mailpit, the mail relay | `playbooks/site.yml`, tag `mailpit` | `mailpit_group` |
| Nautobot, the record of addresses and hardware | `playbooks/site.yml`, tag `nautobot` | `nautobot_group` |
| Package upgrade, one guest after another; it stops at the first that fails | `playbooks/upgrade.yml`, not part of `site.yml` | `mailpit_group` |

`rotate-phpipam-passwords.yml` renews the two database passwords of phpIPAM and runs on its own. Its first run only
stores the passwords in use.

Three more playbooks work through Nautobot's API and change no guest:

- `nautobot-sync-in.yml` writes chosen components into Nautobot. Without switches it writes nothing.
- `homebox-feed.yml` copies the hardware from Nautobot to Homebox. Without its switch it only counts.
- `nautobot-drift.yml` compares Nautobot with the published inventory and reports the difference.

`nautobot-service-tokens.yml` is started by hand to renew the logins of these playbooks.

## Installation

Install the collections in the Nix development shell:

```sh
nix develop --command ansible-galaxy collection install -r requirements.yml -p .ansible/collections
```

## Usage

Run the site playbook for one service:

```sh
nix develop --command ansible-playbook playbooks/site.yml --limit haproxy_group,localhost --check --diff
```

`inventory/load_tofu.yml` adds the hosts at the start of each run. The shared
role `dryvist.homelab.inventory_resolve` picks each container's connection.

## Adding a service

1. Name its group and tags in `inventory/load_tofu.yml`.
2. Add its play to `playbooks/site.yml` and its values to `inventory/group_vars/`.

## Runtime environment variable names

- `ACME_EMAIL`
- `AWS_ACME_ACCESS_KEY_ID`
- `AWS_ACME_SECRET_ACCESS_KEY`
- `AWS_REGION`
- `BAO_ADDR`
- `BAO_CACERT`
- `BAO_TOKEN`
- `HAPROXY_STATS_PASSWORD`
- `KEEPALIVED_AUTH_PASS`
- `LLM_LARGE_RUNNER_HOST`
- `LLM_LARGE_RUNNER_IP`
- `MAILPIT_RELAY_HOST`, `MAILPIT_RELAY_PORT`, `MAILPIT_RELAY_USERNAME`, `MAILPIT_RELAY_PASSWORD`, all optional
- `OPENBAO_APPROLE_APPS_ROLE_ID` and `_SECRET_ID` for Nautobot
- `OPENBAO_SEED_WRITER_TOKEN` for the renewal of phpIPAM's passwords
- `POSTGRES_APPS_PRIMARY_HOST`
- `PROXMOX_BMC_ADDRESSES`
- `PROXMOX_IP_ADDRESSES`
- `PROXMOX_SSH_KEY_PATH`
- `PROXMOX_SUBDOMAIN`
- `ROUTE53_ZONE_ID`
- `TECHNITIUM_DNS_ADMIN_PASSWORD`
- `TECHNITIUM_DNS_API_TOKEN`
- `TOFU_INVENTORY_PATH`
- `TOFU_INVENTORY_S3_URI`
- `WALL_KIOSK_CLIENTS`

## Validate

```sh
nix develop --command env POSTGRES_APPS_PRIMARY_HOST=apps-database PROXMOX_SUBDOMAIN=apps.example.test \
  TOFU_INVENTORY_PATH="$PWD/tests/fixtures/inventory.json" ansible-playbook tests/verify_inventory.yml
uvx --with pyyaml pytest -q tests
nix develop --command ansible-playbook tests/template_render/verify/haproxy.yml -e render_tmp=/tmp
nix develop --command ansible-playbook tests/template_render/verify/traefik.yml -e render_tmp=/tmp
nix develop --command pre-commit run --all-files
```
