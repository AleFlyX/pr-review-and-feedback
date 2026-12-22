"""Build a club's inbox from subscription records."""


def inbox(records):
    return [r["email"] for r in records if r["active"]]
