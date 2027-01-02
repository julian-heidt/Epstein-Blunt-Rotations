/**
 * Privacy page, linked from the footer. It states only what this site stores
 * and sends, as the code does it. Keep it in step with api.js, leaderboard.py
 * and the server configuration when any of those change.
 */
export default function PrivacyPage() {
  return (
    <div className="privacy-screen">
      <p>
        <a href="/">← Back to home</a>
      </p>
      <h1 className="privacy-title">Privacy</h1>

      <section className="privacy-section">
        <h2>Cookie</h2>
        <p>
          <code>ebr_voter</code> is set only when you vote on a table, and it is
          renewed on each vote. It holds a random ID, not your name, and it
          expires 24 hours after your last vote. It lets the site refuse a
          second vote on the same table from the same browser during that time.
          Earlier versions of this site set a cookie named{" "}
          <code>voter_token</code> on every visit. This page deletes it on your
          next visit.
        </p>
      </section>

      <section className="privacy-section">
        <h2>Local storage</h2>
        <p>
          <code>ebr-theme</code> and <code>ebr-mode</code> remember your colour
          theme and dark or light mode. They stay in your browser and are not
          sent to us.
        </p>
      </section>

      <section className="privacy-section">
        <h2>Saved tables</h2>
        <p>
          A table is saved with the names on it and the time it was made, so it
          has a link and can be voted on. A saved table holds no IP address and
          no voter ID.
        </p>
      </section>

      <section className="privacy-section">
        <h2>Votes</h2>
        <p>
          A vote stores the voter ID, the table and whether it was an up or down
          vote. It is deleted 24 hours after it was cast.
        </p>
      </section>

      <section className="privacy-section">
        <h2>Server logs and traces</h2>
        <p>
          The web server writes a log line for each request. It holds the client
          IP address, the page path and query, the referrer, the browser's user
          agent and the time. The API writes its own line for each request with
          the request path, query and status. The address in that line is the
          web server's, not yours. When a visitor hits a rate limit (saving
          tables is limited to 10 a minute), the API also logs that visitor's IP
          address and the endpoint. Our central log store keeps these lines for
          14 days.
        </p>
        <p>
          The API also sends timing traces to our monitoring system. Each trace
          records the request path, the query string, the user agent and the
          client address, which is the web server's. Traces are kept for the
          retention period of that monitoring system.
        </p>
      </section>

      <section className="privacy-section">
        <h2>Cloudflare</h2>
        <p>
          The site is served through Cloudflare, which receives the IP address
          and user agent of each visitor in order to deliver the site. See{" "}
          <a
            href="https://www.cloudflare.com/privacypolicy/"
            target="_blank"
            rel="noreferrer"
          >
            Cloudflare's privacy policy
          </a>
          .
        </p>
      </section>

      <section className="privacy-section">
        <h2>Wikimedia Commons</h2>
        <p>
          Photos are loaded from Wikimedia Commons. When your browser loads one,
          Wikimedia receives your IP address and user agent. See{" "}
          <a
            href="https://foundation.wikimedia.org/wiki/Privacy_policy"
            target="_blank"
            rel="noreferrer"
          >
            the Wikimedia privacy policy
          </a>
          .
        </p>
      </section>

      <section className="privacy-section">
        <h2>What we do not use</h2>
        <p>
          No analytics, advertising or third-party tracking scripts. The fonts
          are served from this site.
        </p>
      </section>
    </div>
  );
}
