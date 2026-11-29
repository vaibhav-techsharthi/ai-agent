"""
main.py — Entry point for XYZ Industrial Plant Multi-Agent Simulation.

Usage:
    python main.py                     # run indefinitely (Ctrl+C to stop)
    python main.py --cycles 5          # run exactly 5 monitoring cycles
    python main.py --cycles 3 --fast   # fast mode (no delay between cycles)
    python main.py --demo              # run 3 cycles in demo/offline mode

Environment variables (in .env):
    GEMINI_API_KEY   = your Gemini API key (optional — falls back to rule-based)
    GEMINI_MODEL     = gemini-3.5-flash-lite (default)
"""

import argparse
import sys
from colorama import Fore, Style

from gemini_client import gemini_available, GEMINI_API_KEY
from orchestrator import Orchestrator


def parse_args():
    parser = argparse.ArgumentParser(
        description="XYZ Plant Multi-Agent Sensor Monitoring Simulation"
    )
    parser.add_argument(
        "--cycles", type=int, default=None,
        help="Number of monitoring cycles to run (default: infinite)"
    )
    parser.add_argument(
        "--fast", action="store_true",
        help="Remove delay between cycles (useful for testing)"
    )
    parser.add_argument(
        "--demo", action="store_true",
        help="Run 3 cycles quickly (demo mode, Gemini not required)"
    )
    return parser.parse_args()


def print_banner():
    print(f"{Fore.CYAN}")
    print(r"""
  ▄▀█ █▀▀ ▄▀█ █▀ █▀ █▀▀ █▀▀ █▀█ █▀
  █▀█ █▄▄ █▀█ ▄█ ▄█ █▄▄ █▄▄ █▀▀ ▄█
    """)
    print(f"  Multi-Agent Industrial Sensor Monitoring System{Style.RESET_ALL}")
    print()


def main():
    args = parse_args()
    print_banner()

    # ── Gemini status ──
    if gemini_available():
        print(f"  {Fore.GREEN}✓ Gemini API connected (model: gemini-3.5-flash-lite).{Style.RESET_ALL}")
        print(f"    Agents will use Gemini for reasoning.\n")
    else:
        if GEMINI_API_KEY and "your_gemini_api_key_here" not in GEMINI_API_KEY:
            print(f"  {Fore.YELLOW}⚠ Gemini API key found but connection failed.{Style.RESET_ALL}")
        else:
            print(f"  {Fore.YELLOW}⚠ No Gemini API key set.{Style.RESET_ALL}")
        print(f"    Running in {Fore.CYAN}offline / rule-based mode{Style.RESET_ALL}.")
        print(f"    To enable Gemini: edit .env and set GEMINI_API_KEY=<your key>\n")

    # ── Configure run ──
    if args.demo:
        cycles = 3
        delay  = 0.5
    else:
        cycles = args.cycles        # None → infinite
        delay  = 0.0 if args.fast else 2.0

    orchestrator = Orchestrator()
    orchestrator.run_forever(max_cycles=cycles, delay=delay)


if __name__ == "__main__":
    main()
