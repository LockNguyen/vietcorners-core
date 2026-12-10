import { InstallGate } from "@vietcorners/core/onboarding";
import { SignIn } from "./SignIn";

export default function WelcomePage() {
  return (
    <InstallGate appName="Core demo">
      <SignIn />
    </InstallGate>
  );
}
