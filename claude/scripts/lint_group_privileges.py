#!/usr/bin/env python3
"""A privilege is a LADDER of ranks; an independent capability gets no privilege.

In v20, groups that share a `privilege_id` render as ONE single-select dropdown -
`res.groups.privilege.placeholder` defaults to "No", which is the empty option at the top. So
same-privilege groups are **mutually exclusive**: a user holds exactly one of them.

That is right for a rank ladder (Sales Team Lead -> Sales Manager -> Sector Manager -> Director)
and wrong for a capability. On 2026-11-24 the owner spotted the consequence on screen: twelve
unrelated flags shared the "Real State Project" dropdown, so an Admin of real-estate projects
could not also tick an installment as paid, and a Financial Manager could not be a Sales Manager.

This check keeps that from drifting back.

Rule: for every privilege holding more than one group, the groups must EITHER form a connected
chain of implications, OR be listed below as a deliberate mutually-exclusive set. A group that
is neither on a ladder nor in a declared exclusive set is a capability wearing a rank's clothes.

The second case is real and the allowlist exists for it: the three approval roles are mutually
exclusive ON PURPOSE - separation of duties - rather than being rungs. The allowlist is the
place where "we meant this" has to be written down, which is the point: adding to it is a
visible decision, not an accident.

Exit 0 when clean, 1 otherwise. Run from the repo root.
"""

import glob
import re
import sys
from collections import defaultdict

#: Privileges whose groups are deliberately mutually exclusive without forming a ladder.
#: Each entry needs a reason, and each is an owner decision - see the decisions log.
EXCLUSIVE_SETS = {
    # Owner, 2026-11-24: the three approvers of one document must be three different people,
    # so sharing a single-select privilege is exactly the behaviour wanted. The Director
    # implies all three and so stands outside the set.
    'privilege_approvals': 'separation of duties between the three approval roles',
}

GROUP_RE = re.compile(r'<record id="([^"]+)" model="res\.groups">(.*?)</record>', re.S)
PRIV_RE = re.compile(r'privilege_id"\s+ref="([^"]+)"')
REF_RE = re.compile(r"ref\('([^']+)'\)")


def collect():
    groups = {}
    for path in sorted(glob.glob('isky_*/security/*.xml')):
        text = open(path, encoding='utf-8').read()
        for match in GROUP_RE.finditer(text):
            gid, body = match.group(1), match.group(2)
            if gid.startswith(('base.', 'account.', 'sales_team.')):
                continue        # extending a core group, not declaring one
            priv = PRIV_RE.search(body)
            groups[gid] = {
                'file': path,
                'priv': priv.group(1).split('.')[-1] if priv else None,
                'implies': {r.split('.')[-1] for r in REF_RE.findall(body)},
            }
    return groups


def main():
    groups = collect()
    if not groups:
        print('lint_group_privileges: no isky security file found - run from the repo root')
        return 1

    by_priv = defaultdict(list)
    for gid, g in groups.items():
        if g['priv']:
            by_priv[g['priv']].append(gid)

    offenders = []
    for priv, gids in sorted(by_priv.items()):
        if len(gids) < 2 or priv in EXCLUSIVE_SETS:
            continue
        members = set(gids)
        for gid in gids:
            implies_sibling = bool(groups[gid]['implies'] & members)
            implied_by_sibling = any(
                gid in groups[other]['implies'] for other in gids if other != gid)
            if not implies_sibling and not implied_by_sibling:
                offenders.append((priv, gid, groups[gid]['file']))

    if offenders:
        print('FAIL - these groups share a privilege but are not part of its ladder, so they')
        print('       are silently mutually exclusive with every sibling. Either give them an')
        print('       implication that places them on the ladder, or remove privilege_id so')
        print('       they render as their own checkbox:')
        for priv, gid, path in offenders:
            print('  %-44s in privilege %-38s (%s)' % (gid, priv, path))
        return 1

    ladders = {p: len(g) for p, g in by_priv.items()
               if len(g) > 1 and p not in EXCLUSIVE_SETS}
    loose = sum(1 for g in groups.values() if not g['priv'])
    print('lint_group_privileges: clean - %d privilege ladder(s), %d declared exclusive set(s), '
          '%d independent capability group(s).'
          % (len(ladders), len(EXCLUSIVE_SETS), loose))
    return 0


if __name__ == '__main__':
    sys.exit(main())
