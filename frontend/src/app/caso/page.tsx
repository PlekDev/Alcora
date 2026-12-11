import type { Metadata } from "next";
import { CaseWorkspace } from "@/components/case/CaseWorkspace";

export const metadata: Metadata = {
  title: "Mi caso · Alcora",
};

export default function CasoPage() {
  return <CaseWorkspace />;
}
