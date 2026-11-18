#!/usr/bin/env python3
"""B13's acceptance gate: no v18 empty-group ACL rows survive in the isky modules.

v20 changed `ir.access` semantics (`odoo/addons/base/models/ir_access.py:131,358`): a row
**with** a group is a *permission* (it grants), a row with **no** group is a *restriction* (it
grants nothing). In v18 a groupless row meant "grant to everyone", so the v18 -> v20 security
merge silently turned 36 models into fully inaccessible ones. The owner's 2026-11-15 decision
replaced them with a two-layer group per domain: User = read-only (`r`), Admin = full `crud`,
Admin implies User.

This check is file-level only - it never touches a database, so it is cheap enough to run before
every gate. The runtime half of the proof is
`isky_18_realestate_developer_sales_crm/tests/test_acl_v20_two_layer.py`, which drives real
non-superuser personas against the models named here.

Three checks:

  1. No model whose rows are *all* groupless with an empty domain - such a model grants nothing
     to anyone and is the exact B13 symptom.
  2. No groupless + empty-domain row at all. A groupless row is only meaningful in v20 when it
     carries a domain (then it is a real restriction, which is correct and left alone); with an
     empty domain it is dead weight that makes the file read as if v18 rules still applied.
  3. Every group xmlid a CSV references is declared as a `res.groups` record in some module's
     `security/*.xml`, or belongs to a core addon (`base.`, `account.`, ...). A typo here is an
     install-time failure, so catching it in the lint is strictly cheaper.

Exit 0 when clean, 1 otherwise. Run from the repo root.
"""

import csv
import glob
import os
import re
import sys

ISKY_PREFIX = 'isky_'

# Group xmlids owned by Odoo core / standard addons. These are not declared in this repo, so
# check 3 cannot resolve them and must not try.
CORE_MODULES = (
    'base', 'account', 'sales_team', 'sale', 'purchase', 'stock', 'hr', 'mail', 'analytic',
    'project', 'crm', 'uom', 'product', 'documents', 'portal',
)


def acl_files():
    """The isky modules' ACL files. The legacy `arkzayed_*` modules are out of scope - they are
    not edited (the standing legacy rule) and their v18 rows are not ours to convert."""
    return sorted(
        path for path in glob.glob('*/security/ir.access.csv')
        if path.split(os.sep)[0].startswith(ISKY_PREFIX)
    )


def declared_groups():
    """Every `res.groups` xmlid declared in this repo, as both `module.id` and bare `id`.

    Bare ids are accepted because a CSV may reference a group its own module declares without
    the module prefix, which is how most rows in this repo are written.
    """
    found = set()
    for path in glob.glob('*/security/*.xml'):
        module = path.split(os.sep)[0]
        with open(path, encoding='utf-8') as handle:
            text = handle.read()
        for match in re.finditer(r'<record\s+id="([^"]+)"\s+model="res\.groups"', text):
            found.add(match.group(1))
            found.add('%s.%s' % (module, match.group(1)))
    return found


def main():
    paths = acl_files()
    if not paths:
        print('lint_acl_v20: no isky ir.access.csv found - run from the repo root')
        return 1

    declared = declared_groups()
    dead_rows = []          # check 2
    dead_models = []        # check 1
    unresolved = []         # check 3

    for path in paths:
        with open(path, encoding='utf-8-sig', newline='') as handle:
            rows = [row for row in csv.DictReader(handle) if (row.get('id') or '').strip()]

        by_model = {}
        for row in rows:
            model = (row.get('model_id') or '').strip()
            group = (row.get('group_id/id') or '').strip()
            domain = (row.get('domain') or '').strip()
            by_model.setdefault(model, []).append((row['id'].strip(), group, domain))

            if not group and not domain:
                dead_rows.append((path, row['id'].strip(), model))
            if group and group not in declared:
                if group.split('.')[0] not in CORE_MODULES:
                    unresolved.append((path, row['id'].strip(), group))

        for model, model_rows in sorted(by_model.items()):
            if all(not group and not domain for _rid, group, domain in model_rows):
                dead_models.append((path, model, len(model_rows)))

    if dead_models:
        print('FAIL check 1 - models whose every ACL row is groupless with an empty domain,')
        print('              so they grant nothing to anyone (the B13 symptom):')
        for path, model, count in dead_models:
            print('  %s: %s (%d row(s))' % (path, model, count))

    if dead_rows:
        print('FAIL check 2 - groupless + empty-domain rows. Give the row a group (a v20')
        print('              permission) or a domain (a v20 restriction), or delete it:')
        for path, rid, model in dead_rows:
            print('  %s: %s -> %s' % (path, rid, model))

    if unresolved:
        print('FAIL check 3 - group xmlids no security/*.xml in this repo declares:')
        for path, rid, group in unresolved:
            print('  %s: %s -> %s' % (path, rid, group))

    if dead_models or dead_rows or unresolved:
        return 1

    print('lint_acl_v20: clean - %d ACL file(s), every row either grouped or domain-bearing, '
          'every group xmlid declared.' % len(paths))
    return 0


if __name__ == '__main__':
    sys.exit(main())
