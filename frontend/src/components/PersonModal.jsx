import { useEffect, useId, useRef, useState } from "react";
import PersonPhoto from "./PersonPhoto";
import { WIKI_LIST_URL } from "../legal";

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * Modal overlay showing person details on seat click.
 * A modal dialog: focus moves in on open, Tab stays inside, and focus goes
 * back to the seat that opened it on close.
 */
export default function PersonModal({ person, onClose }) {
  const dialogRef = useRef(null);
  const closeRef = useRef(null);
  const titleId = useId();

  // Close on Escape key; keep Tab inside the dialog
  useEffect(() => {
    const handler = (e) => {
      if (e.key === "Escape") {
        onClose();
        return;
      }
      if (e.key !== "Tab" || !dialogRef.current) return;
      const items = [...dialogRef.current.querySelectorAll(FOCUSABLE)];
      if (items.length === 0) return;
      const first = items[0];
      const last = items[items.length - 1];
      // Focus outside the dialog (for example after a click on plain text, which
      // leaves focus on the body) must not let Tab reach the page behind it.
      if (!dialogRef.current.contains(document.activeElement)) {
        e.preventDefault();
        (e.shiftKey ? last : first).focus();
        return;
      }
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [onClose]);

  // Move focus in on open, and return it to the opener on close
  useEffect(() => {
    const opener = document.activeElement;
    closeRef.current?.focus();
    return () => {
      if (opener && typeof opener.focus === "function") opener.focus();
    };
  }, []);

  // Prevent body scroll while modal is open
  useEffect(() => {
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = "";
    };
  }, []);

  const [failedUrl, setFailedUrl] = useState(null);
  const credit =
    person.photo_url && person.photo_url !== failedUrl
      ? person.photo_credit
      : null;

  const emailBadge = person.email_count
    ? person.email_count >= 100
      ? "appears in 100+ emails"
      : person.email_count >= 20
        ? `appears in ${person.email_count} emails`
        : `appears in ${person.email_count} email${person.email_count === 1 ? "" : "s"}`
    : null;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        ref={dialogRef}
        onClick={(e) => e.stopPropagation()}
      >
        <button
          className="modal-close"
          aria-label="Close"
          ref={closeRef}
          onClick={onClose}
        >
          ✕
        </button>

        <div className="modal-header">
          <PersonPhoto
            person={person}
            className="modal-photo"
            initialsClassName="modal-photo modal-initials"
            onFail={setFailedUrl}
          />
          <div className="modal-meta">
            <h2 className="modal-name" id={titleId}>
              {person.name}
            </h2>
            {emailBadge && <span className="modal-badge">{emailBadge}</span>}
            {person.section_letter && (
              <span className="modal-section">
                Section: {person.section_letter}
              </span>
            )}
          </div>
        </div>

        {credit && (
          <p className="modal-credit">
            {credit.url?.startsWith("https://commons.wikimedia.org/") ? (
              <a href={credit.url} target="_blank" rel="noreferrer">
                Photo: {credit.author}, {credit.license}
              </a>
            ) : (
              <>
                Photo: {credit.author}, {credit.license}
              </>
            )}
          </p>
        )}

        <div className="modal-body">
          {person.description && (
            <>
              <p className="modal-description">{person.description}</p>
              <p className="modal-text-credit">
                Text:{" "}
                <a href={WIKI_LIST_URL} target="_blank" rel="noreferrer">
                  Wikipedia, CC BY-SA 4.0
                </a>
              </p>
            </>
          )}
          {person.jmail_description &&
            person.jmail_description !== person.description && (
              <p className="modal-jmail-desc">
                <em>jmail:</em> {person.jmail_description}
              </p>
            )}
        </div>

        <div className="modal-links">
          {person.wikipedia_url && (
            <a
              href={person.wikipedia_url}
              target="_blank"
              rel="noreferrer"
              className="modal-link"
            >
              Wikipedia ↗
            </a>
          )}
          {person.jmail_url && (
            <a
              href={person.jmail_url}
              target="_blank"
              rel="noreferrer"
              className="modal-link"
            >
              jmail.world ↗
            </a>
          )}
        </div>
      </div>
    </div>
  );
}
