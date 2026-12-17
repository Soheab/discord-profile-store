import { InlineNotice, Text } from "@discord-mana/components";
import { Link } from "react-router";

import { useLegal } from "../api/hooks.ts";
import { ErrorNotice, Loading, Page, Section, SourceCodeLink } from "../components/ui.tsx";

export function TermsPage() {
  const legal = useLegal();
  if (legal.isPending) {
    return <Loading />;
  }
  if (legal.isError) {
    return <ErrorNotice error={legal.error} onRetry={() => void legal.refetch()} />;
  }
  const info = legal.data;

  return (
    <Page title="Terms of Service">
      <Section title="Using Profile Store" description={`Version ${info.terms_version} · Effective ${info.effective_date}`}>
        <div className="prose">
          <Text variant="body-sm/normal">
            Use your own Discord account and only upload or share content you have permission to use.
            Respect the site&apos;s limits and other people&apos;s accounts and data.
          </Text>
        </div>
      </Section>

      <Section title="Live Discord features">
        <div className="prose">
          <Text variant="body-sm/normal">
            You can sign in, open saved snapshots, and import share files without connecting a Discord user token.
            You&apos;ll need to connect your token to view your live profile, save it as a new snapshot, or apply a snapshot.
          </Text>
          <Text variant="body-sm/normal">
            Discord{" "}
            <a href="https://support.discord.com/hc/en-us/articles/115002192352-Automated-User-Accounts-Self-Bots">
              prohibits automating regular accounts
            </a>. Using live sync can lead to Discord restricting or closing your account.
          </Text>
        </div>
      </Section>

      <Section title="Changes to these policies">
        <div className="prose">
          <Text variant="body-sm/normal">
            When the Terms or <Link to="/privacy">Privacy Policy</Link> change, you need to accept the current
            versions again to keep using your account. You can delete your account at any time, including from the
            review screen before you accept the updated policies.
          </Text>
        </div>
      </Section>

      <Section title="Availability and questions">
        <div className="prose">
          <Text variant="body-sm/normal">
            The site may be unavailable from time to time, and changes at Discord can affect live features.
            If there&apos;s a look you want to keep, export it as a share file.
          </Text>
          <Text variant="body-sm/normal">
            For questions about these terms, email{" "}
            <a href={`mailto:${info.contact}`}>{info.contact}</a>.
          </Text>
        </div>
      </Section>
    </Page>
  );
}

export function PrivacyPage() {
  const legal = useLegal();
  if (legal.isPending) {
    return <Loading />;
  }
  if (legal.isError) {
    return <ErrorNotice error={legal.error} onRetry={() => void legal.refetch()} />;
  }
  const info = legal.data;

  return (
    <Page title="Privacy Policy">
      <Section title="Your account" description={`Version ${info.privacy_version} · Effective ${info.effective_date}`}>
        <div className="prose">
          <Text variant="body-sm/normal">
            When you sign in, Discord provides your account ID, username, display name, avatar information, and basic
            details about your servers. The site uses this information to identify your account and show the right
            profiles and servers. The temporary Discord sign-in token is discarded after login.
          </Text>
          <Text variant="body-sm/normal">
            The site uses a session cookie to keep you signed in and uses your IP address to limit repeated requests.
            Drafts and appearance settings are saved in your browser.
          </Text>
        </div>
      </Section>

      <Section title="Snapshots and live sync">
        <div className="prose">
          <Text variant="body-sm/normal">
            The site stores the snapshots and server layouts you save or import, including their profile details and
            images. When you apply a snapshot, the site sends the changes to Discord. If you send someone a share file,
            they get a copy of the fields you chose to export.
          </Text>
          <Text variant="body-sm/normal">
            Connecting a Discord user token is optional. The site checks that it matches your account, stores it
            encrypted in the database, and uses it to read or update your live profile on Discord. You can remove
            it from <Link to="/account">Account</Link> at any time.
          </Text>
        </div>
      </Section>

      <Section title="Usage statistics">
        <div className="prose">
          <Text variant="body-sm/normal">
            When analytics is on, the site records in-app activity such as sign-ins and snapshot saves, linked to your
            Profile Store account ID. These events never include your Discord data, including your Discord account ID,
            profile details, or tokens. The dashboard shows totals. Event records are kept for 395 days by default.
          </Text>
          <Text variant="body-sm/normal">
            When visit summaries are on, the site sends Discord counts of page loads by broad category.
            These summaries contain only counts and category names.
          </Text>
        </div>
      </Section>

      <Section title="Your choices">
        <div className="prose">
          <Text variant="body-sm/normal">
            From <Link to="/account">Account</Link>, you can download account information, sign out other sessions,
            or delete your Profile Store account. Deleting your account removes your saved profiles, layouts, sessions,
            and connected token from the site. Some usage records can remain until the analytics retention period ends.
            You can also delete your account from the review screen without accepting updated policies.
          </Text>
          <Text variant="body-sm/normal">
            For questions or requests about your data, contact {info.operator} at <a href={`mailto:${info.contact}`}>{info.contact}</a>.
          </Text>
        </div>
      </Section>
    </Page>
  );
}

export function AboutPage() {
  const legal = useLegal();
  if (legal.isPending) {
    return <Loading />;
  }
  if (legal.isError) {
    return <ErrorNotice error={legal.error} onRetry={() => void legal.refetch()} />;
  }
  const info = legal.data;

  return (
    <Page title="About Profile Store">
      <Section title="What this is">
        <div className="prose">
          <Text variant="body-sm/normal">
            Profile Store lets you save snapshots of your Discord global and per-server profiles so you can switch
            between looks without redoing everything by hand. It supports display names, nicknames, bios, pronouns,
            avatars, banners, accent and theme colours, display name styles, avatar decorations, nameplates, profile
            effects, profile frames, typing indicators, server tags, and badge order. You can also preview edits before
            saving, keep local drafts in your browser, and share profile bundles with other people.
          </Text>
          <Text variant="body-sm/normal">
            This is an independent personal project and has nothing to do with Discord Inc. It is not affiliated with,
            endorsed by, or sponsored by Discord.
          </Text>
          <Text variant="body-sm/normal"><SourceCodeLink /></Text>
        </div>
      </Section>

      <Section title="About Discord's Terms of Service">
        <InlineNotice
          type="warning"
          title="Using a Discord user token is against Discord's Terms of Service"
          message="Automating a regular Discord account breaks Discord's Terms of Service and could lead to account warnings, locks, or a ban. Only use the live sync and apply features if you're okay with that risk."
        />
        <div className="prose">
          <Text variant="body-sm/normal">
            Discord doesn&apos;t offer an official OAuth2 API for reading or changing your profile bio, avatar, banner,
            theme colours, collectibles, badge order, or per-server profiles. Because of that, the only way to pull your
            live profile or apply changes back to Discord is with your own Discord user token.
          </Text>
          <Text variant="body-sm/normal">
            You don&apos;t need to add a user token just to sign in. Without one, you can still log in with Discord
            OAuth2 and view, edit, import, export, or delete your saved snapshots. If you do add a token, you can
            remove it anytime from the Account page.
          </Text>
          <Text variant="body-sm/normal">
            The backend tries to stay as low-key as possible: it never opens a Discord gateway connection, only sends
            normal HTTPS requests when you actually click refresh, save, or apply, and skips fields that haven&apos;t
            changed so it doesn&apos;t spam Discord&apos;s API. Still, nobody can promise Discord won&apos;t take action
            on accounts that use third-party tools.
          </Text>
        </div>
      </Section>

      <Section title="How your token and data are handled">
        <div className="prose">
          <Text variant="body-sm/normal">
            <strong>Discord login:</strong> OAuth2 sign-in only asks for the <code>identify</code> and{" "}
            <code>guilds</code> scopes. The OAuth tokens are discarded right after login, and your browser gets a single
            HttpOnly session cookie (only its SHA-256 hash is stored in the database).
          </Text>
          <Text variant="body-sm/normal">
            <strong>Your user token:</strong> If you add one, the server checks that it belongs to the same Discord
            account you logged in with, encrypts it with <a href="https://en.wikipedia.org/wiki/Galois/Counter_Mode" target="_blank" rel="noreferrer">AES-256-GCM</a>, and never logs it, sends it back to the browser,
            or shares it with anyone.
          </Text>
          <Text variant="body-sm/normal">
            <strong>Local concepts:</strong> Drafts you save as local concepts only live in your browser&apos;s local
            storage. They never get sent to the server unless you save or apply them.
          </Text>
          <Text variant="body-sm/normal">
            <strong>Your control:</strong> On the Account page you can remove your token, revoke other active sessions,
            export your account data as JSON, or delete your account and everything tied to it for good.
          </Text>
        </div>
      </Section>

      <Section title="Who runs this">
        <div className="prose">
          <Text variant="body-sm/normal">
            Built and run by {info.operator}. Contact: <a href={`mailto:${info.contact}`}>{info.contact}</a> ·{" "}
            <a href="https://soheab.com" target="_blank" rel="noreferrer">
              soheab.com
            </a>
          </Text>
          <Text variant="body-sm/normal">
            <Link to="/terms">Terms of Service</Link> · <Link to="/privacy">Privacy Policy</Link>
          </Text>
        </div>
      </Section>
    </Page>
  );
}
