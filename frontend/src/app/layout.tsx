import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {
 title: "NexGenCV AI — Resume Intelligence",
 description: "Transparent resume analysis, target-role skill comparison and optional Gemini coaching.",
 metadataBase: new URL("https://nexgencv-ai.vercel.app"),
};
export default function RootLayout({children}:{children:React.ReactNode}){
 return <html lang="en"><body>{children}</body></html>;
}
