"""Agent identity, RBAC, scoped tokens and tenant boundaries. (S4-P07)

An agent is its own principal, not "the user's session": it gets a distinct identity, the smallest
set of permissions for the job, short-lived tokens bound to one audience, and it can never cross a
tenant boundary. (Google SRE, "AI engineering for reliable operations"; MCP authorization spec
2026-07-28: OAuth 2.1, RFC 8707 resource indicators, audience-bound tokens, no token passthrough.)
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass

AUTH_REASONS = frozenset({"expired", "bad_signature", "wrong_audience", "missing_scope",
                          "malformed", "tenant_mismatch"})


class AuthError(Exception):
    """Authentication/authorization failure. ``reason`` is one of ``AUTH_REASONS``."""

    def __init__(self, reason: str, message: str = ""):
        if reason not in AUTH_REASONS:
            raise ValueError(f"unknown AuthError reason {reason!r}")
        super().__init__(f"{reason}: {message}" if message else reason)
        self.reason = reason


@dataclass(frozen=True)
class AgentIdentity:
    """A non-human principal. ``on_behalf_of`` names the human (or upstream principal) the agent is
    acting for, if any. The agent's own ``agent_id`` is what goes into audit logs."""

    agent_id: str
    tenant: str
    roles: frozenset[str] = frozenset()
    on_behalf_of: str | None = None


def covers(granted: str, requested: str) -> bool:
    """Does permission ``granted`` cover ``requested``?

    * ``"*"`` covers everything.
    * ``"res:*"`` (a trailing ``:*``) covers every permission starting with ``"res:"``, including
      ``"res:*"`` itself and deeper ones like ``"res:read:own"``; it does NOT cover bare ``"res"``.
    * anything else covers only the identical string.

    So ``covers("tickets:read", "tickets:*")`` is False: a narrow grant never covers a wide request.
    """
    raise NotImplementedError


class RBAC:
    """Role-based access control: ``role_permissions`` maps role → set of permission strings.

    * ``permissions(identity)`` → frozenset union of the permissions of the identity's roles
      (unknown roles contribute nothing).
    * ``allows(identity, permission)`` → True if any of those permissions ``covers`` it.
    """

    def __init__(self, role_permissions: dict[str, set[str]]):
        self.role_permissions = {r: set(p) for r, p in role_permissions.items()}

    def permissions(self, identity: AgentIdentity) -> frozenset[str]:
        raise NotImplementedError

    def allows(self, identity: AgentIdentity, permission: str) -> bool:
        raise NotImplementedError


def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64d(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


_REQUIRED_CLAIMS = ("sub", "tenant", "aud", "scope", "iat", "exp")


class TokenIssuer:
    """Issues and verifies short-lived, scoped, audience-bound tokens
    (a tiny stdlib JWT look-alike).

    Token format: ``<payload>.<signature>`` where
      * ``payload``   = base64url (no ``=`` padding) of the UTF-8 JSON claims,
      * ``signature`` = base64url (no padding) of ``HMAC-SHA256(secret, payload.encode("ascii"))``.

    Claims (all required): ``sub`` (agent_id), ``tenant``, ``roles`` (sorted list), ``obo``
    (on_behalf_of or None), ``aud`` (audience), ``scope`` (sorted list of str), ``iat`` (clock()),
    ``exp`` (iat + ttl), ``jti`` (random id, so two tokens are never identical).

    ``issue(identity, scopes, audience, ttl=300)``:
      * ``ttl <= 0`` → ValueError.
      * every requested scope must be allowed by ``rbac.allows(identity, scope)``, otherwise
        PermissionError naming the scope (least privilege: a token never exceeds its holder's role).

    ``verify(token, audience, required_scope=None) -> claims`` raises ``AuthError`` with the first
    failing check, in this order:
      1. ``"malformed"``: not exactly two non-empty base64url segments separated by ``"."``.
      2. ``"bad_signature"``: the HMAC does not match (compare with ``hmac.compare_digest``).
      3. ``"malformed"``: the payload is not a JSON object containing every required claim.
      4. ``"expired"``: ``clock() >= exp``.
      5. ``"wrong_audience"``: ``aud != audience``. A token minted for server A is useless at B;
         B must never forward (pass through) the token it received.
      6. ``"missing_scope"``: ``required_scope`` is given and no scope in the token ``covers`` it.
    """

    def __init__(self, secret: bytes, rbac: RBAC, clock: Callable[[], float] = time.time):
        if not secret:
            raise ValueError("secret must be non-empty")
        self.secret = secret
        self.rbac = rbac
        self.clock = clock

    def issue(self, identity: AgentIdentity, scopes: list[str] | set[str], audience: str,
              ttl: float = 300) -> str:
        raise NotImplementedError

    def verify(self, token: str, audience: str, required_scope: str | None = None) -> dict:
        raise NotImplementedError


def check_tenant(identity: AgentIdentity, resource_tenant: str) -> None:
    """Hard tenant boundary: raise ``AuthError("tenant_mismatch")`` unless
    ``identity.tenant == resource_tenant``. No role, not even ``"*"``, crosses tenants."""
    raise NotImplementedError


_ = (binascii, hashlib, hmac, json, secrets)  # used by your implementation
