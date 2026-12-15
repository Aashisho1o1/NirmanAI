import type { CompanyProfile, RankedOpportunity } from "../types";

type Props = { picked: RankedOpportunity; profile: CompanyProfile; onChangeBid: () => void };

export function ProposalPage({ picked }: Props) {
  return <p className="text-sm">{picked.opportunity.title}</p>;
}
