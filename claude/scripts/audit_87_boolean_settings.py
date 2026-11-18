#!/usr/bin/env python3
"""#87 pre-upgrade audit: which Boolean settings will CHANGE BEHAVIOUR on the v20 upgrade.

On Odoo 18, `ir.config_parameter.get_param` returned the stored **string**, so a setting stored
as 'False' was **truthy**. Four readers in this product took the value bare and tested it with
`if value:`, which meant unticking the box in Settings had no effect at all. v20 removed
get_param, and #84 migrated those readers to `get_bool`, which parses through `str2bool` - so
after the upgrade these settings start obeying their stored value.

That is a fix, but it is a **behaviour change that reaches clients**: a feature a client believed
was off (box unticked) was in fact running, and will now stop. This script reports, per database,
exactly which of those settings are about to change and in which direction, so the change can be
discussed before the upgrade rather than discovered after it.

Read-only. It opens each database, reads `ir_config_parameter`, and writes nothing.

    claude/scripts/audit_87_boolean_settings.py <db> [<db> ...]
    claude/scripts/audit_87_boolean_settings.py --all-matching realestate

Credentials come from an Odoo config file named in GRE_CONF (default ./gre_test.conf), the same
rule run_gate.sh follows - no password lives in this file (rule 3).

Exit 0 when no database will change behaviour, 1 when at least one will, 2 on a usage error.
"""

import os
import re
import sys

try:
    import psycopg2
except ImportError:
    sys.exit("psycopg2 is required: use the Odoo venv interpreter")

# key -> (what it controls, which reader was wrong on v18)
AFFECTED = {
    'realestate.apply_cents_in_last_line': (
        'installment rounding: truncate the last line to whole units',
        'sales_crm/models/core/sale_reservation.py'),
    'realestate.apply_to_nearer_ten': (
        'installment rounding: round the last line to the nearer ten',
        'sales_crm/models/core/sale_reservation.py'),
    'realestate.enable_unit_hold': (
        'the CRM Unit Hold feature and its release cron',
        'sales_crm/models/core/crm_lead.py'),
    'realestate.enable_reservation_expiry_cron': (
        'the reservation expiry cron and the remaining-time display',
        'sales_crm/models/core/sale_reservation.py'),
}

USAGE = """usage:
  audit_87_boolean_settings.py <db> [<db> ...]     audit the named databases
  audit_87_boolean_settings.py --all-matching <s>  audit every database whose name contains <s>

Read-only. Credentials come from the Odoo config named in GRE_CONF (default ./gre_test.conf).
Exit 0 when nothing changes behaviour, 1 when at least one database does, 2 on a usage error."""

# v20's str2bool (odoo/tools/misc.py): these spellings are False, anything else parses True
FALSE_WORDS = ('n', 'no', '0', 'false', 'f', 'off')


def v18_truthiness(stored):
    """What `if get_param(key):` did on v18 - a non-empty STRING is truthy."""
    if stored is None:
        return False          # key absent -> get_param returned False
    return bool(stored)       # '' is falsy; 'False' is TRUE, which is the bug


def v20_truthiness(stored):
    """What `get_bool(key)` returns on v20."""
    if stored is None or stored == '':
        return False          # absent or empty -> the default, False
    return stored.strip().lower() not in FALSE_WORDS


def conn_params(conf_path):
    if not os.access(conf_path, os.R_OK):
        sys.exit("config not readable: %s (set GRE_CONF)" % conf_path)
    text = open(conf_path).read()

    def opt(name, default=None):
        m = re.search(r'^\s*%s\s*=\s*(.*?)\s*$' % name, text, re.M)
        return m.group(1) if m else default
    return {
        'host': opt('db_host', 'localhost'),
        'port': int(opt('db_port', '5432')),
        'user': opt('db_user'),
        'password': opt('db_password'),
    }


def audit(dbname, params):
    """[(key, stored, v18, v20)] for the settings whose behaviour changes."""
    cn = psycopg2.connect(dbname=dbname, **params)
    try:
        with cn.cursor() as cr:
            cr.execute("SELECT 1 FROM information_schema.tables "
                       "WHERE table_name = 'ir_config_parameter'")
            if not cr.fetchone():
                return None          # not an Odoo database
            cr.execute("SELECT key, value FROM ir_config_parameter WHERE key = ANY(%s)",
                       [list(AFFECTED)])
            stored = dict(cr.fetchall())
    finally:
        cn.close()
    rows = []
    for key in AFFECTED:
        raw = stored.get(key)
        before, after = v18_truthiness(raw), v20_truthiness(raw)
        if before != after:
            rows.append((key, raw, before, after))
    return rows


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(USAGE)
        return 0 if argv else 2
    params = conn_params(os.environ.get('GRE_CONF', os.path.join(os.getcwd(), 'gre_test.conf')))

    if argv[0] == '--all-matching':
        if len(argv) < 2:
            sys.exit(2)
        cn = psycopg2.connect(dbname='postgres', **params)
        with cn.cursor() as cr:
            cr.execute("SELECT datname FROM pg_database WHERE datistemplate = false "
                       "AND datname LIKE %s ORDER BY datname", ['%%%s%%' % argv[1]])
            dbs = [r[0] for r in cr.fetchall()]
        cn.close()
        print("matched %d database(s) on %r\n" % (len(dbs), argv[1]))
    else:
        dbs = argv

    changed_any = False
    for db in dbs:
        try:
            rows = audit(db, params)
        except psycopg2.Error as exc:
            print("  %-38s SKIPPED (%s)" % (db, str(exc).strip().splitlines()[0][:50]))
            continue
        if rows is None:
            print("  %-38s skipped, not an Odoo database" % db)
            continue
        if not rows:
            print("  %-38s no behaviour change" % db)
            continue
        changed_any = True
        print("  %s  %d SETTING(S) CHANGE:" % (db, len(rows)))
        for key, raw, before, after in rows:
            what, reader = AFFECTED[key]
            print("      %s" % key)
            print("        stored value : %r" % raw)
            print("        on v18       : %s   (what the client actually got)" % ('ON' if before else 'off'))
            print("        on v20       : %s   (what the setting says)" % ('ON' if after else 'off'))
            print("        controls     : %s" % what)
            print("        v18 reader   : %s" % reader)

    if changed_any:
        print("\nAt least one database changes behaviour on upgrade. Each line above is a feature")
        print("the client was getting (or not) regardless of the setting; confirm the new")
        print("behaviour is wanted, or set the box to match what they rely on BEFORE upgrading.")
        return 1
    print("\nNo database changes behaviour for these four settings.")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
