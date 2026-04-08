"""
user_repository.py — User persistence and notification module.

This module provides a clean repository abstraction over a SQLite database
for common user management operations: retrieval, creation, deletion, name
update, and banning. Email notification is handled by a dedicated service
class to respect the Single Responsibility Principle.

Typical usage::

    with UserRepository("users.db") as repo:
        email_service = EmailService()
        repo.create_user("Alice", "alice@example.com", "s3cr3t", email_service)
        user = repo.get_user(1)
        repo.update_user_name(1, "Alicia")
        repo.ban_user(1, "alice@example.com", email_service)
        repo.delete_user(1)
"""

import hashlib
import secrets
import sqlite3
from typing import Optional, Tuple


# ---------------------------------------------------------------------------
# Email notification
# ---------------------------------------------------------------------------


class EmailService:
    """Handles outbound email notifications to users.

    This is a stub implementation that prints to stdout. Replace the body of
    ``send_email`` with a real SMTP/API call without changing any caller code.
    """

    def send_email(self, recipient: str, message: str) -> None:
        """Send an email message to the specified recipient.

        Args:
            recipient: A valid email address string for the intended recipient.
            message: The plain-text body of the email to be sent.

        Raises:
            ValueError: If ``recipient`` is an empty string.
        """
        if not recipient:
            raise ValueError("recipient must not be empty.")
        print(f"Sending email to {recipient}: {message}")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _hash_password(password: str) -> str:
    """Hash a plain-text password using SHA-256 with a random salt.

    A cryptographically random 32-character hex salt is generated with
    ``secrets.token_hex`` and prepended to the digest, separated by ``$``.
    The stored format is ``<salt>$<sha256_hex_digest>``.

    MD5 was intentionally replaced here because it is cryptographically
    broken and unsuitable for password storage.  For production systems
    consider ``bcrypt`` or ``argon2-cffi``; this implementation uses only
    the Python standard library.

    Args:
        password: The plain-text password string to hash.

    Returns:
        A string in the form ``"<salt>$<sha256_hex_digest>"``.

    Raises:
        ValueError: If ``password`` is an empty string.
    """
    if not password:
        raise ValueError("password must not be empty.")
    salt = secrets.token_hex(16)  # 32-char hex string (128-bit entropy)
    digest = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return f"{salt}${digest}"


def _validate_user_id(user_id: int) -> None:
    """Validate that ``user_id`` is a positive integer.

    Args:
        user_id: The identifier to validate.

    Raises:
        TypeError: If ``user_id`` is not an ``int``.
        ValueError: If ``user_id`` is less than or equal to zero.
    """
    if not isinstance(user_id, int):
        raise TypeError(f"user_id must be an int, got {type(user_id).__name__!r}.")
    if user_id <= 0:
        raise ValueError(f"user_id must be a positive integer, got {user_id}.")


# ---------------------------------------------------------------------------
# Repository
# ---------------------------------------------------------------------------


class UserRepository:
    """Repository for user CRUD operations backed by a SQLite database.

    All SQL queries use parameterised placeholders (``?``) to prevent SQL
    injection.  The class supports the context-manager protocol so that the
    underlying database connection is always closed cleanly.

    Attributes:
        _db_path: Path to the SQLite database file.
        _connection: The active ``sqlite3.Connection`` instance.

    Example::

        with UserRepository("users.db") as repo:
            repo.create_user("Bob", "bob@example.com", "hunter2", EmailService())
    """

    def __init__(self, db_path: str) -> None:
        """Initialise the repository and open a database connection.

        Args:
            db_path: Filesystem path (or ``":memory:"``) for the SQLite
                database file.

        Raises:
            sqlite3.OperationalError: If the database file cannot be opened.
        """
        self._db_path = db_path
        self._connection: sqlite3.Connection = sqlite3.connect(db_path)

    # ------------------------------------------------------------------
    # Context-manager support
    # ------------------------------------------------------------------

    def __enter__(self) -> "UserRepository":
        """Return the repository instance for use as a context manager.

        Returns:
            The ``UserRepository`` instance itself.
        """
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        """Close the database connection when exiting the context.

        Args:
            exc_type: Exception type, if any, that caused the context exit.
            exc_val: Exception value, if any.
            exc_tb: Exception traceback, if any.

        Returns:
            ``False`` — exceptions are never suppressed by this method.
        """
        self.close()
        return False

    def close(self) -> None:
        """Close the underlying SQLite database connection.

        Safe to call multiple times; subsequent calls are no-ops once the
        connection is closed.
        """
        if self._connection:
            self._connection.close()

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_user(self, user_id: int) -> Optional[Tuple]:
        """Retrieve a single user record by its primary-key identifier.

        Args:
            user_id: The positive integer primary key of the user to fetch.

        Returns:
            A tuple containing the user row columns, or ``None`` if no user
            with ``user_id`` exists.

        Raises:
            TypeError: If ``user_id`` is not an ``int``.
            ValueError: If ``user_id`` is not a positive integer.
            sqlite3.Error: If the database query fails.
        """
        _validate_user_id(user_id)
        cursor = self._connection.execute(
            "SELECT id, name, email, password FROM users WHERE id = ?",
            (user_id,),
        )
        return cursor.fetchone()

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def create_user(
        self,
        name: str,
        email: str,
        password: str,
        email_service: EmailService,
    ) -> None:
        """Insert a new user record and send a welcome notification.

        The password is hashed with SHA-256 and a random salt before storage;
        the plain-text password is never persisted.

        Args:
            name: The display name of the new user.
            email: The email address of the new user, used for notifications.
            password: The plain-text password; will be hashed before storage.
            email_service: An ``EmailService`` instance used to dispatch the
                welcome email.

        Raises:
            ValueError: If ``name``, ``email``, or ``password`` is empty.
            sqlite3.Error: If the database insert fails; the transaction is
                rolled back automatically.
        """
        if not name:
            raise ValueError("name must not be empty.")
        if not email:
            raise ValueError("email must not be empty.")
        # _hash_password raises ValueError for empty password
        password_hash = _hash_password(password)
        try:
            self._connection.execute(
                "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                (name, email, password_hash),
            )
            self._connection.commit()
        except sqlite3.Error:
            self._connection.rollback()
            raise
        email_service.send_email(email, "Welcome!")

    def update_user_name(self, user_id: int, name: str) -> None:
        """Update the display name of an existing user.

        Args:
            user_id: The positive integer primary key of the user to update.
            name: The new display name string.

        Raises:
            TypeError: If ``user_id`` is not an ``int``.
            ValueError: If ``user_id`` is not positive, or if ``name`` is empty.
            sqlite3.Error: If the database update fails; the transaction is
                rolled back automatically.
        """
        _validate_user_id(user_id)
        if not name:
            raise ValueError("name must not be empty.")
        try:
            self._connection.execute(
                "UPDATE users SET name = ? WHERE id = ?",
                (name, user_id),
            )
            self._connection.commit()
        except sqlite3.Error:
            self._connection.rollback()
            raise

    def ban_user(
        self,
        user_id: int,
        email: str,
        email_service: EmailService,
    ) -> None:
        """Set the ``banned`` flag on a user record and notify them by email.

        Args:
            user_id: The positive integer primary key of the user to ban.
            email: The email address of the user, used for the ban notification.
            email_service: An ``EmailService`` instance used to dispatch the
                ban notification.

        Raises:
            TypeError: If ``user_id`` is not an ``int``.
            ValueError: If ``user_id`` is not positive, or if ``email`` is empty.
            sqlite3.Error: If the database update fails; the transaction is
                rolled back automatically.
        """
        _validate_user_id(user_id)
        if not email:
            raise ValueError("email must not be empty.")
        try:
            self._connection.execute(
                "UPDATE users SET banned = 1 WHERE id = ?",
                (user_id,),
            )
            self._connection.commit()
        except sqlite3.Error:
            self._connection.rollback()
            raise
        email_service.send_email(email, "You have been banned.")

    def delete_user(self, user_id: int) -> None:
        """Permanently remove a user record from the database.

        Args:
            user_id: The positive integer primary key of the user to delete.

        Raises:
            TypeError: If ``user_id`` is not an ``int``.
            ValueError: If ``user_id`` is not a positive integer.
            sqlite3.Error: If the database deletion fails; the transaction is
                rolled back automatically.
        """
        _validate_user_id(user_id)
        try:
            self._connection.execute(
                "DELETE FROM users WHERE id = ?",
                (user_id,),
            )
            self._connection.commit()
        except sqlite3.Error:
            self._connection.rollback()
            raise