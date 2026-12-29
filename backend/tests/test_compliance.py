"""Compliance checks for the public site: privacy link, credits, cookie, licence.

They read the source files, so a change that removes one of these is caught on
the next pytest run with no browser. Each failure says what to restore.
"""

from pathlib import Path

from scraper.photos import UNUSABLE

ROOT = Path(__file__).resolve().parents[2]
FRONT = ROOT / "frontend/src"


def _read(relative):
    return (ROOT / relative).read_text()


def test_footer_has_privacy_link():
    app = _read("frontend/src/App.jsx")
    assert 'href="/privacy"' in app, (
        "Privacy link is missing from the footer. Restore the "
        '<a href="/privacy">Privacy</a> line in the footer of frontend/src/App.jsx.'
    )
    assert 'screen === "privacy"' in app, (
        "The /privacy route does not render. Restore the "
        '{screen === "privacy" && <PrivacyPage />} line in frontend/src/App.jsx.'
    )


def test_footer_has_commons_credit():
    app = _read("frontend/src/App.jsx")
    assert "footer-credit" in app and "Wikimedia Commons" in app, (
        "Photo credit line for Wikimedia Commons is missing from the footer. "
        'Restore the <p className="footer-credit"> paragraph that says "Photos '
        'from Wikimedia Commons" in frontend/src/App.jsx.'
    )


def test_popup_has_wikipedia_text_credit():
    modal = _read("frontend/src/components/PersonModal.jsx")
    assert "Wikipedia, CC BY-SA 4.0" in modal and "modal-text-credit" in modal, (
        'The "Text: Wikipedia, CC BY-SA 4.0" line under each popup description is '
        "missing. Restore it in frontend/src/components/PersonModal.jsx, directly "
        "under the modal-description paragraph, linked to WIKI_LIST_URL."
    )
    assert modal.index("modal-text-credit") > modal.index("modal-description"), (
        "The popup text credit must come after the description it credits. Move "
        "the modal-text-credit paragraph under the modal-description paragraph."
    )


def test_voter_cookie_lasts_24_hours():
    api = _read("frontend/src/api.js")
    assert "VOTER_COOKIE_MAX_AGE_SECONDS = 24 * 60 * 60" in api, (
        "The voter cookie must last 24 hours to match the vote. Set "
        "VOTER_COOKIE_MAX_AGE_SECONDS = 24 * 60 * 60 in frontend/src/api.js."
    )
    assert "maxAgeDays" not in api and "365" not in api, (
        "A 365-day voter cookie is back in frontend/src/api.js. Remove it and use "
        "VOTER_COOKIE_MAX_AGE_SECONDS."
    )
    ensure = api.split("export function ensureVoterToken()", 1)[1].split("\n}", 1)[0]
    assert "_setCookie(VOTER_COOKIE, token, VOTER_COOKIE_MAX_AGE_SECONDS)" in ensure, (
        "ensureVoterToken() must rewrite the cookie with VOTER_COOKIE_MAX_AGE_SECONDS "
        "on every vote, not only when it is missing. Put the _setCookie call after "
        "the token line in frontend/src/api.js."
    )


def test_legacy_voter_cookie_cleared_on_load():
    api = _read("frontend/src/api.js")
    assert "export function clearLegacyVoterCookie()" in api, (
        "frontend/src/api.js lost clearLegacyVoterCookie(), which expires the old "
        "voter_token cookie. Restore it."
    )
    app = _read("frontend/src/App.jsx")
    assert "clearLegacyVoterCookie()" in app, (
        "App.jsx does not call clearLegacyVoterCookie() on page load. Restore the "
        "useEffect that calls it, so the old long-lived voter_token cookie is removed."
    )


def test_voter_cookie_set_only_on_vote():
    api = _read("frontend/src/api.js")
    read_only = api.split("export function getVoterToken()", 1)[1].split("}", 1)[0]
    assert "_setCookie" not in read_only, (
        "getVoterToken() in frontend/src/api.js sets the cookie. It must only read "
        "it. Move the cookie write into ensureVoterToken(), which the vote calls."
    )
    vote = _read("frontend/src/components/VoteButtons.jsx")
    assert "ensureVoterToken()" in vote, (
        "VoteButtons.jsx must call ensureVoterToken() when someone votes, so the "
        "cookie is made on the vote and not on page load."
    )
    app = _read("frontend/src/App.jsx")
    assert "ensureVoterToken" not in app, (
        "App.jsx calls ensureVoterToken() on page load, which makes the cookie for "
        "every visitor. Only VoteButtons.jsx may call it, on a vote."
    )


def test_daniel_siad_photo_is_held():
    name = "Daniel Siad prior to his death on July 2026.png"
    assert name in UNUSABLE, (
        "Daniel Siad's photo has no Commons credit, so it must stay held. Restore "
        "the file name in UNUSABLE in backend/scraper/photos.py. Add a credit from "
        "its Commons page first if one can be found, then remove it from UNUSABLE."
    )


def test_seat_photo_is_free_and_credited():
    assert (FRONT.parent / "public/epstein.jpg").exists(), (
        "The seat photo file frontend/public/epstein.jpg is missing. Restore it "
        "from the Commons file named in NOTICE, or pick another free photo and "
        "update the credit in App.jsx and NOTICE."
    )
    seat = _read("frontend/src/components/EpsteinSeat.jsx")
    assert 'src="/epstein.jpg"' in seat, (
        "EpsteinSeat.jsx does not use /epstein.jpg. Point its img src at the "
        "credited seat photo."
    )
    app = _read("frontend/src/App.jsx")
    assert "SEAT_PHOTO_URL" in app, (
        "The seat photo credit is missing from the footer. Restore the Seat photo "
        "link in the footer-credit paragraph of frontend/src/App.jsx."
    )


def test_license_split_code_and_content():
    license_text = _read("LICENSE")
    assert license_text.startswith("MIT License"), (
        "LICENSE must hold the MIT text for the code. Restore it from the MIT "
        "template, and keep the CC BY-SA legal code in LICENSE-CONTENT."
    )
    content = _read("LICENSE-CONTENT")
    assert content.startswith("Attribution-ShareAlike 4.0 International"), (
        "LICENSE-CONTENT must be the official CC BY-SA 4.0 legal code, unchanged. "
        "Re-download https://creativecommons.org/licenses/by-sa/4.0/legalcode.txt."
    )
    notice = _read("NOTICE")
    assert "Photos keep the licence" in notice, (
        "NOTICE must say photos keep their own licences, not CC BY-SA. Restore the "
        "'Not covered by CC BY-SA' section in NOTICE."
    )
    assert "photos and the seat photo" not in license_text, (
        "LICENSE puts the photos under CC BY-SA again. Photos keep their own "
        "licences: restore the wording in LICENSE that says so."
    )
    assert (
        "en.wikipedia.org/wiki/List_of_people_named_in_the_Epstein_files" in notice
    ), (
        "NOTICE lost the Wikipedia source link. Restore the source list from the "
        "old LICENSE into NOTICE."
    )
