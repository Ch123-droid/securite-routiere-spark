import "./globals.css";
export const metadata = { title: "Sécurité routière au Maroc · Spark", description: "Tableau de bord décisionnel — accidents 2021-2024" };
const THEME = `try{var t=localStorage.getItem("theme")||(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light");document.documentElement.dataset.theme=t}catch(e){}`;
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (<html lang="fr" suppressHydrationWarning><head><script dangerouslySetInnerHTML={{ __html: THEME }} /></head><body>{children}</body></html>);
}
