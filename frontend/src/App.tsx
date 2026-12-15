import { useCallback, useEffect, useState } from "react";
import { getActiveProfile, listProfiles, setActiveProfile } from "./api";
import { Header, isTab, type Tab } from "./components/Header";
import { Loading, Notice, errorMessage } from "./components/ui";
import { DiscoverPage } from "./discover/DiscoverPage";
import { ProfilePage } from "./profile/ProfilePage";
import { ProposalPage } from "./proposal/ProposalPage";
import type { CompanyProfile, RankedOpportunity } from "./types";

type Session = { profiles: CompanyProfile[]; active: CompanyProfile };

const tabFromHash = (): Tab => {
  const hash = window.location.hash.slice(1);
  return isTab(hash) ? hash : "profile";
};

export function App() {
  const [tab, setTab] = useState<Tab>(tabFromHash);
  const [session, setSession] = useState<Session | null>(null);
  const [bootError, setBootError] = useState<string | null>(null);
  const [switchingTo, setSwitchingTo] = useState<string | null>(null);
  const [switchError, setSwitchError] = useState<string | null>(null);
  const [picked, setPicked] = useState<RankedOpportunity | null>(null);

  useEffect(() => {
    const onHash = () => setTab(tabFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    Promise.all([listProfiles(), getActiveProfile()])
      .then(([profiles, active]) => setSession({ profiles, active }))
      .catch((err) => setBootError(errorMessage(err)));
  }, []);

  const goTo = useCallback((next: Tab) => {
    window.location.hash = next;
    setTab(next);
  }, []);

  /** Makes `profile` the active company and replaces its stale copy in the list. */
  const adopt = useCallback((profile: CompanyProfile) => {
    setSession((s) => ({
      profiles: s ? s.profiles.map((p) => (p.id === profile.id ? profile : p)) : [profile],
      active: profile,
    }));
  }, []);

  // A pick was ranked for the previous company, so switching companies clears it.
  const switchProfile = useCallback(async (id: string) => {
    setSwitchingTo(id);
    setSwitchError(null);
    try {
      adopt(await setActiveProfile(id));
      setPicked(null);
    } catch (err) {
      setSwitchError(`Could not switch company. ${errorMessage(err)}`);
    } finally {
      setSwitchingTo(null);
    }
  }, [adopt]);

  const pick = useCallback((ranked: RankedOpportunity) => {
    setPicked(ranked);
    goTo("proposal");
  }, [goTo]);

  if (bootError) {
    return (
      <main className="mx-auto max-w-xl p-10">
        <Notice tone="error">Could not load company profiles. {bootError}</Notice>
      </main>
    );
  }
  if (!session) {
    return <main className="mx-auto max-w-xl p-10"><Loading>Loading company profiles…</Loading></main>;
  }

  const { profiles, active } = session;
  return (
    <div className="min-h-screen">
      <Header tab={tab} onTab={goTo} profiles={profiles} active={active} switchingTo={switchingTo} onSwitch={switchProfile} />
      <main className="mx-auto max-w-[1440px] px-6 py-6">
        {switchError && <div className="mb-4"><Notice tone="error">{switchError}</Notice></div>}
        <div hidden={tab !== "profile"}>
          <ProfilePage
            key={`${active.id}:${active.updated_at}`}
            profile={active}
            profiles={profiles}
            switchingTo={switchingTo}
            onSwitch={switchProfile}
            onSaved={adopt}
          />
        </div>
        <div hidden={tab !== "discover"}>
          <DiscoverPage profile={active} onPick={pick} />
        </div>
        <div hidden={tab !== "proposal"}>
          {picked ? (
            <ProposalPage key={`${picked.opportunity.id}:${active.id}`} picked={picked} profile={active} onChangeBid={() => goTo("discover")} />
          ) : (
            <Notice tone="info">
              No opportunity picked yet.{" "}
              <button type="button" className="font-medium text-navy-700 underline" onClick={() => goTo("discover")}>
                Go to Step 1 to pick a bid.
              </button>
            </Notice>
          )}
        </div>
      </main>
    </div>
  );
}
