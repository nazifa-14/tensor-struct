import { Sidebar } from "@/components/shell/Sidebar";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="mx-auto flex max-w-[1440px] gap-8 px-4 lg:px-6">
      <Sidebar />
      <main id="main" className="min-w-0 flex-1 py-6">{children}</main>
    </div>
  );
}
