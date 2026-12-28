import asyncio
import inspect
import unittest
from typing import Annotated
from unittest.mock import AsyncMock, MagicMock, patch

from app import leaderboard
from pydantic import TypeAdapter, ValidationError


class VoterTokenHeaderTest(unittest.TestCase):
    def test_token_comes_from_header(self):
        """The voter token parameter is bound to the X-Voter-Token header."""
        param = inspect.signature(leaderboard.get_rotation).parameters["x_voter_token"]
        self.assertEqual(param.default.alias, "X-Voter-Token")

    def test_header_token_length_and_pattern_capped(self):
        """The header token rejects over-long and non-hex values, like VoteRequest."""
        field = (
            inspect.signature(leaderboard.get_rotation)
            .parameters["x_voter_token"]
            .default
        )
        adapter = TypeAdapter(Annotated[str, *field.metadata])
        adapter.validate_python("a" * 36)
        with self.assertRaises(ValidationError):
            adapter.validate_python("a" * 101)
        with self.assertRaises(ValidationError):
            adapter.validate_python("GHIJ-not-hex")

    def test_vote_status_uses_header_token(self):
        """The header value is the voter_token used to look up the vote."""
        db = MagicMock()
        db.rotations.find_one = AsyncMock(return_value={"table_hash": "h"})
        db.votes.find_one = AsyncMock(return_value={"vote": 1})
        with patch.object(leaderboard, "get_db", return_value=db):
            out = asyncio.run(
                leaderboard.get_rotation.__wrapped__(None, "h", x_voter_token="tok")
            )
        db.votes.find_one.assert_awaited_once_with(
            {"table_hash": "h", "voter_token": "tok"}
        )
        self.assertEqual(out["user_vote"], 1)


if __name__ == "__main__":
    unittest.main()
