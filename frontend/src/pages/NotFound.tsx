import { InlineNotice } from "@discord-mana/components";

import { LinkButton, Page } from "../components/ui.tsx";

export function NotFoundPage() {
  return (
    <Page title="Page not found">
      <InlineNotice type="info" message="That page doesn't exist." />
      <div>
        <LinkButton to="/" text="Back to home" variant="primary" />
      </div>
    </Page>
  );
}
