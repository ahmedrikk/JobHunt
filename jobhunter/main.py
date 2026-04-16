import argparse
import sys
import shutil
import logging
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from jobhunter.config import set_active_user, get_active_user, PROFILES_DIR
from jobhunter.profile_loader import load_profile
from jobhunter.database import init_db

console = Console()
logger = logging.getLogger("jobhunter")


def handle_user_set(args):
    """Sets the active user."""
    name = args.name.lower()
    profile_path = PROFILES_DIR / f"USER_PROFILE_{name.upper()}.md"
    
    if not profile_path.exists():
        console.print(f"[red]❌ Profile not found: {profile_path}[/red]")
        sys.exit(1)
        
    set_active_user(name)
    console.print(f"[green]✅ Active user set to: {name.capitalize()}[/green]")
    console.print(f"   Profile: {profile_path}")

def handle_user_show(args):
    """Shows the active user profile details."""
    active_user = get_active_user()
    if not active_user:
        console.print("[yellow]⚠️ No active user set. Use 'jobhunter user set <name>'[/yellow]")
        sys.exit(1)
        
    try:
        profile = load_profile(active_user)
        
        console.print(Panel(
            f"[bold cyan]👤 Active User: {profile.name.get('full', active_user.capitalize())}[/bold cyan]\n"
            f"   [bold]Email:[/bold] {profile.contact.get('email', 'N/A')}\n"
            f"   [bold]Target Roles:[/bold] {', '.join(profile.target_roles)}\n"
            f"   [bold]Salary Minimum:[/bold] {profile.salary_requirements.get('Minimum', 'N/A')}",
            title="User Summary",
            expand=False
        ))
        
        # Details Table
        table = Table(title="Work Experience Overview")
        table.add_column("Company/Dates", style="cyan", no_wrap=True)
        table.add_column("Title", style="magenta")
        table.add_column("Master Bullets", justify="right", style="green")
        
        for exp in profile.work_experience:
            table.add_row(exp.company_and_dates, exp.title, str(len(exp.master_bullets)))
            
        console.print(table)
            
    except Exception as e:
        console.print(f"[red]❌ Error loading profile: {str(e)}[/red]")

def handle_user_create(args):
    """Creates a new user profile from template."""
    name = args.name.lower()
    profile_path = PROFILES_DIR / f"USER_PROFILE_{name.upper()}.md"
    template_path = PROFILES_DIR / "USER_PROFILE_TEMPLATE.md"
    
    if profile_path.exists():
        console.print(f"[yellow]⚠️ Profile already exists: {profile_path}[/yellow]")
        sys.exit(1)
        
    if not template_path.exists():
        console.print(f"[red]❌ Template not found at {template_path}[/red]")
        sys.exit(1)
        
    shutil.copy2(template_path, profile_path)
    console.print(f"[green]📝 Created new profile: {profile_path}[/green]")
    console.print("   Please edit this file with the new user's information.")

def handle_user_list(args):
    """Lists all available user profiles."""
    active_user = get_active_user()
    console.print("[bold]Available User Profiles:[/bold]")
    
    found = False
    for file in PROFILES_DIR.glob("USER_PROFILE_*.md"):
        if "TEMPLATE" in file.name:
            continue
        found = True
        name = file.stem.replace("USER_PROFILE_", "").lower()
        active_mark = "[green](active)[/green]" if name == active_user else ""
        console.print(f"   - {name} {active_mark}")
        
    if not found:
        console.print("   [yellow]No profiles found.[/yellow]")


def handle_search(args):
    """Run job scrapers for the active user."""
    from rich.progress import Progress, SpinnerColumn, TextColumn

    active_user = get_active_user()
    if not active_user:
        console.print("[yellow]⚠️ No active user set. Use 'jobhunter user set <name>'[/yellow]")
        sys.exit(1)

    try:
        profile = load_profile(active_user)
    except Exception as e:
        console.print(f"[red]❌ Error loading profile: {e}[/red]")
        sys.exit(1)

    # Ensure database tables exist
    init_db()

    import re
    def _clean(text: str) -> str:
        """Strip parenthetical annotations like ($70K-$100K) or (preferred)."""
        return re.sub(r'\s*\([^)]*\)', '', text).strip()

    # Clean profile fields — roles/locations may contain annotations
    target_roles = [_clean(r) for r in profile.target_roles[:5]] if profile.target_roles else ["Software Engineer"]
    # Filter out entries that become empty or are just notes like "NOT willing to relocate..."
    target_roles = [r for r in target_roles if r and not r.startswith("NOT")]

    locations = [_clean(l) for l in profile.locations[:3]] if profile.locations else ["Remote"]
    locations = [l for l in locations if l and not l.startswith("NOT")]

    deal_breakers = profile.deal_breakers

    pages = args.pages
    hours_old = args.hours_old
    skip_indeed = args.skip_indeed
    skip_linkedin = args.skip_linkedin
    skip_google = args.skip_google
    skip_enrichment = args.skip_enrichment

    console.print(Panel(
        f"[bold cyan]👤 User:[/bold cyan] {active_user.capitalize()}\n"
        f"[bold]Roles:[/bold] {', '.join(target_roles)}\n"
        f"[bold]Locations:[/bold] {', '.join(locations)}\n"
        f"[bold]Deal Breakers:[/bold] {', '.join(deal_breakers) if deal_breakers else 'None'}\n"
        f"[bold]Pages:[/bold] {pages}\n"
        f"[bold]Hours Old:[/bold] {hours_old}\n"
        f"[bold]Indeed:[/bold] {'Skip' if skip_indeed else 'Enabled'}\n"
        f"[bold]LinkedIn:[/bold] {'Skip' if skip_linkedin else 'Enabled'}\n"
        f"[bold]Google:[/bold] {'Skip' if skip_google else 'Enabled'}\n"
        f"[bold]Enrichment:[/bold] {'Skip' if skip_enrichment else 'Enabled'}",
        title="🔍 Search Configuration",
        expand=False,
    ))

    all_indeed_ids = []
    all_linkedin_ids = []
    all_google_ids = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:

        # ── Indeed ────────────────────────────────────────────────────────
        if not skip_indeed:
            from jobhunter.scrapers.indeed_scraper import IndeedScraper
            indeed = IndeedScraper(deal_breakers=deal_breakers)

            for role in target_roles:
                for loc in locations:
                    task = progress.add_task(f"Indeed: '{role}' in {loc}...")
                    new_ids = indeed.search_jobs(role, loc, pages=pages, hours_old=hours_old)
                    all_indeed_ids.extend(new_ids)
                    progress.update(task, completed=True, description=f"Indeed: '{role}' in {loc} → {len(new_ids)} new")

        # ── LinkedIn ──────────────────────────────────────────────────────
        if not skip_linkedin:
            from jobhunter.scrapers.linkedin_scraper import LinkedInScraper
            linkedin = LinkedInScraper(deal_breakers=deal_breakers)

            ln_pages = min(pages, 3)  # Cap LinkedIn at 3 pages
            for role in target_roles:
                for loc in locations:
                    task = progress.add_task(f"LinkedIn: '{role}' in {loc}...")
                    new_ids = linkedin.search_jobs(role, loc, pages=ln_pages, hours_old=hours_old)
                    all_linkedin_ids.extend(new_ids)
                    progress.update(task, completed=True, description=f"LinkedIn: '{role}' in {loc} → {len(new_ids)} new")

        # ── Google ────────────────────────────────────────────────────────
        if not skip_google:
            from jobhunter.scrapers.google_scraper import GoogleScraper
            google_scraper_obj = GoogleScraper(deal_breakers=deal_breakers)

            for role in target_roles:
                for loc in locations:
                    task = progress.add_task(f"Google: '{role}' in {loc}...")
                    new_ids = google_scraper_obj.search_jobs(role, loc, pages=pages, hours_old=hours_old)
                    all_google_ids.extend(new_ids)
                    progress.update(task, completed=True, description=f"Google: '{role}' in {loc} → {len(new_ids)} new")


        # ── Hiring Manager Enrichment ─────────────────────────────────────
        enrichment_stats = {"processed": 0, "found": 0, "skipped": 0}
        if not skip_enrichment and all_linkedin_ids:
            from jobhunter.enrichment.hiring_manager import HiringManagerFinder
            finder = HiringManagerFinder(deal_breakers=deal_breakers)
            task = progress.add_task(f"Enriching {len(all_linkedin_ids)} LinkedIn jobs...")
            try:
                enrichment_stats = finder.enrich_batch(all_linkedin_ids)
            finally:
                finder.close()
            progress.update(task, completed=True, description=f"Enrichment: {enrichment_stats['found']} managers found")

    # ── Auto-score all unscored jobs ──────────────────────────────────────
    try:
        from jobhunter.tailor import score_all_unscored
        scored = score_all_unscored()
        if scored:
            logger.info("Auto-scored %d jobs (keyword-based)", scored)
    except Exception as e:
        logger.warning("Auto-scoring failed: %s", e)

    # ── Summary ───────────────────────────────────────────────────────────
    total = len(all_indeed_ids) + len(all_linkedin_ids) + len(all_google_ids)
    console.print()
    console.print(Panel(
        f"[bold green]✅ Search Complete[/bold green]\n\n"
        f"  [bold]Indeed:[/bold]    {len(all_indeed_ids)} new jobs\n"
        f"  [bold]LinkedIn:[/bold]  {len(all_linkedin_ids)} new jobs\n"
        f"  [bold]Google:[/bold]    {len(all_google_ids)} new jobs\n"
        f"  [bold]Total:[/bold]     {total} new jobs\n\n"
        f"  [dim]Hiring managers found: {enrichment_stats['found']}[/dim]",
        title="📊 Results",
        expand=False,
    ))

    if total > 0:
        console.print("\n[dim]Next steps:[/dim]")
        console.print("  • View in GUI:  [cyan]streamlit run jobhunter/app.py[/cyan]")
        console.print("  • View status:  [cyan]python -m jobhunter.main status[/cyan]")


def handle_status(args):
    """Show pipeline status summary."""
    from jobhunter.database import get_pipeline_stats

    active_user = get_active_user() or "all"
    init_db()
    stats = get_pipeline_stats(active_user)

    console.print(Panel(
        f"[bold]Pipeline Status[/bold] ({active_user.capitalize()})\n\n"
        f"  Discovered:  {stats.get('discovered', 0)}\n"
        f"  Ready:       {stats.get('ready', 0)}\n"
        f"  Applied:     {stats.get('applied', 0)}\n"
        f"  Responses:   {stats.get('responses', 0)}\n"
        f"  Interviews:  {stats.get('interviews', 0)}",
        title="📊 Pipeline",
        expand=False,
    ))


def main():
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    parser = argparse.ArgumentParser(description="JobHunter: Agentic Job Application Assistant")
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    # User command group
    user_parser = subparsers.add_parser("user", help="User profile management")
    user_subparsers = user_parser.add_subparsers(dest="user_command", required=True)
    
    # user set
    set_parser = user_subparsers.add_parser("set", help="Set active user")
    set_parser.add_argument("name", help="Username to set as active")
    set_parser.set_defaults(func=handle_user_set)
    
    # user show
    show_parser = user_subparsers.add_parser("show", help="Show current user profile summary")
    show_parser.set_defaults(func=handle_user_show)
    
    # user create
    create_parser = user_subparsers.add_parser("create", help="Create new user from template")
    create_parser.add_argument("name", help="Username to create")
    create_parser.set_defaults(func=handle_user_create)
    
    # user list
    list_parser = user_subparsers.add_parser("list", help="List all users")
    list_parser.set_defaults(func=handle_user_list)

    # Search command
    search_parser = subparsers.add_parser("search", help="Run job scrapers for active user")
    search_parser.add_argument("--pages", type=int, default=5, help="Pages per query (default: 5)")
    search_parser.add_argument("--hours-old", type=int, default=24, help="Filter jobs posted within this many hours (default: 24)")
    search_parser.add_argument("--skip-indeed", action="store_true", help="Skip Indeed scraping")
    search_parser.add_argument("--skip-linkedin", action="store_true", help="Skip LinkedIn scraping")
    search_parser.add_argument("--skip-google", action="store_true", help="Skip Google scraping")
    search_parser.add_argument("--skip-enrichment", action="store_true", help="Skip hiring manager enrichment")
    search_parser.set_defaults(func=handle_search)

    # Status command
    status_parser = subparsers.add_parser("status", help="Show pipeline status")
    status_parser.set_defaults(func=handle_status)

    args = parser.parse_args()

    # Universal dispatch via func attribute
    if hasattr(args, "func"):
        args.func(args)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
