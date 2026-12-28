import asyncio
import inspect
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app import leaderboard


class VoterTokenHeaderTest(unittest.TestCase):
    def test_token_comes_from_header(self):
        """The voter token parameter is bound to the X-Voter-Token header."""
        param = inspect.signature(leaderboard.get_rotation).parameters["x_voter_token"]
        self.assertEqual(param.default.alias, "X-Voter-Token")

    def test_vote_status_uses_header_token(self):
        """The header value is the voter_token used to look up the vote."""
        db = MagicMock()
        db.rotations.find_one = AsyncMock(return_value={"table_hash": "h"})
        db.votes.find_one = AsyncMock(return_value={"vote": 1})
        with patch.object(leaderboard, "get_db", return_value=db):
            out = asyncio.run(leaderboard.get_rotation("h", x_voter_token="tok"))
        db.votes.find_one.assert_awaited_once_with(
            {"table_hash": "h", "voter_token": "tok"}
        )
        self.assertEqual(out["user_vote"], 1)


if __name__ == "__main__":
    unittest.main()
