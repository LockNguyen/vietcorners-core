import { SignOutButton } from "./SignOutButton";
import { getSignedInUser } from "@vietcorners/core/auth/server";

export default async function SettingsPage() {
  const user = await getSignedInUser();

  return (
    <div className="demo-page">
      <h2>Settings</h2>
      <p>A short page. Switching here from Home does not animate.</p>
      <p>Signed in as {user?.email}</p>
      <SignOutButton />
    </div>
  );
}
