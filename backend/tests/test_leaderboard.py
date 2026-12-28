import asyncio
import inspect
import unittest
from typing import Annotated
from unittest.mock import AsyncMock, MagicMock, call, patch

from app import leaderboard
from app.models import RotationCreate, VoteRequest
from fastapi import HTTPException, Response
from pydantic import TypeAdapter, ValidationError
from pymongo.errors import DuplicateKeyError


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
                leaderboard.get_rotation.__wrapped__(
                    None, Response(), "h", x_voter_token="tok"
                )
            )
        db.votes.find_one.assert_awaited_once_with(
            {"table_hash": "h", "voter_token": "tok"}
        )
        self.assertEqual(out["user_vote"], 1)


class TableHashTest(unittest.TestCase):
    def test_hash_collision_raises(self):
        """A saved row with other slugs under the same hash is refused."""
        db = MagicMock()
        db.rotations.find_one = AsyncMock(
            return_value={"table_hash": "h", "slugs": ["x", "y", "z"]}
        )
        body = RotationCreate(slugs=["a", "b", "c"])
        with (
            patch.object(leaderboard, "get_db", return_value=db),
            self.assertRaises(HTTPException) as caught,
        ):
            asyncio.run(leaderboard.save_rotation.__wrapped__(None, body))
        self.assertEqual(caught.exception.status_code, 500)
        db.rotations.insert_one.assert_not_called()

    def test_matching_slugs_return_saved_row(self):
        """A saved row with the same slugs is returned without its slugs."""
        db = MagicMock()
        db.rotations.find_one = AsyncMock(
            return_value={"table_hash": "h", "slugs": ["a", "b", "c"], "people": []}
        )
        body = RotationCreate(slugs=["c", "a", "b"])
        with patch.object(leaderboard, "get_db", return_value=db):
            out = asyncio.run(leaderboard.save_rotation.__wrapped__(None, body))
        self.assertEqual(out, {"table_hash": "h", "people": []})


class VoteCountTest(unittest.TestCase):
    def _db(self, insert_error=None):
        db = MagicMock()
        db.rotations.find_one = AsyncMock(
            side_effect=[{"table_hash": "h"}, {"table_hash": "h", "score": 0}]
        )
        db.rotations.update_one = AsyncMock()
        db.votes.find_one = AsyncMock(return_value=None)
        db.votes.insert_one = AsyncMock(side_effect=insert_error)
        return db

    def test_failed_insert_undoes_count(self):
        """A duplicate vote insert reverses the count and still returns 409."""
        db = self._db(insert_error=DuplicateKeyError("dup"))
        body = VoteRequest(vote=1, voter_token="a" * 36)
        with (
            patch.object(leaderboard, "get_db", return_value=db),
            self.assertRaises(HTTPException) as caught,
        ):
            asyncio.run(leaderboard.vote_rotation.__wrapped__(None, "h", body))
        self.assertEqual(caught.exception.status_code, 409)
        self.assertEqual(
            db.rotations.update_one.await_args_list,
            [
                call({"table_hash": "h"}, {"$inc": {"score": 1, "upvotes": 1}}),
                call({"table_hash": "h"}, {"$inc": {"score": -1, "upvotes": -1}}),
            ],
        )

    def test_successful_vote_counts_once(self):
        """A vote that saves is counted once, before the vote record is written."""
        db = self._db()
        body = VoteRequest(vote=-1, voter_token="a" * 36)
        with patch.object(leaderboard, "get_db", return_value=db):
            out = asyncio.run(leaderboard.vote_rotation.__wrapped__(None, "h", body))
        db.rotations.update_one.assert_awaited_once_with(
            {"table_hash": "h"}, {"$inc": {"score": -1, "downvotes": 1}}
        )
        self.assertEqual(out["user_vote"], -1)


if __name__ == "__main__":
    unittest.main()
