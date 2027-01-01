"""The repository the accounts services share.

One module of its own so each service module can import the same instance instead of
building another (D-101). The type is the protocol, so a test can swap it.
"""

from apps.accounts.repositories import AccountRepository, DjangoAccountRepository

_repo: AccountRepository = DjangoAccountRepository()
