import Link from "next/link";
import { Titan_One } from "next/font/google";
import { Button } from "@/components/ui/button";

const titanOne = Titan_One({
  subsets: ["latin"],
  weight: "400",
});

function Navbar() {
  return (
    <header className="w-full border-b border-border">
      <div className="container mx-auto flex h-16 items-center justify-between px-4">
        <Link href="/" className={`${titanOne.className} text-lg tracking-tight`}>
          AI Time Tracker
        </Link>
        <nav className="hidden md:flex items-center gap-6 text-sm text-muted-foreground">
          <Link href="#features" className="hover:text-foreground transition-colors">
            Features
          </Link>
          <Link href="#pricing" className="hover:text-foreground transition-colors">
            Pricing
          </Link>
          <Link href="#about" className="hover:text-foreground transition-colors">
            About
          </Link>
        </nav>
        <div className="flex items-center gap-2">
          <Button variant="ghost" size="sm" asChild>
            <Link href="/auth">Sign in</Link>
          </Button>
          <Button size="sm">Get started</Button>
        </div>
      </div>
    </header>
  );
}

export { Navbar };
