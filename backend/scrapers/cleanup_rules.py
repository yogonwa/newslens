CLEANUP_RULES = {
    "universal": [
        "#wm-ipp-base",  # Wayback banner
        "#wm-ipp-print",
        "#wm-archive-search",
        "#wm-nav-captures"
    ],
    "cnn.com": {
        "strip": [
            "header.header__wrapper-outer",  # Full header wrapper (recent structure)
            "div.ad-slot-header",            # Container pushing page down
            "div#page-header",               # Legacy CNN page container
            "div#nav",                       # Top-level nav
            ".zn-banner-text",               # Legacy banner content block
            ".ad-slot"                       # General ad containers
        ]
    },
    "foxnews.com": {
        "strip": [
            ".site-header",
            "#desktop_desk-hp-lb1",
            ".ad-container",
            "header.site-header",                 # catch semantic tag
            "div.ad-container.desktop",           # tighter match
            "div#ad-container, div#ad-top"        # fallback banners
        ]
    },
    "nytimes.com": {
        "strip": [
            "header",                                 # General header tag
            "nav[role='navigation']",                 # Main nav container
            "nav[aria-label='Sections']",             # Section navigation
            "div[data-testid='masthead-container']",  # Header container (semantic)
            "div.dfp-ad-top-wrapper",                 # Top ad wrapper
            "#dfp-ad-top",                            # Explicit top ad slot
            "#after-dfp-ad-top",                      # Ad buffer element
            ".ad"                                     # Fallback: all ad containers
        ]
    },
    "usatoday.com": {
        "strip": [
            "header.s-site-header",              # Legacy site header
            "div#gnt_header",                    # Newer header wrapper
            ".gnt_ad",                           # Standard ad class
            "div#ad-top",                        # Top-level S3 ad container
            "aside[aria-label='advertisement']"  # Ad block seen in Wayback
        ]
    },
    "washingtonpost.com": {
        "strip": [
            "#site-header",                               # Main site header
            ".pb-f-ads",                                  # General ad containers
            "header",                                     # Fallback semantic tag
            "nav[data-qa='top-nav']",                     # Top navigation bar
            "div[data-testid='placeholder-box']",         # Pre-content ad slot
            "div[class*='adslot']",                       # Class-based ad containers
            "div[class*='hide-for-print']",               # Non-content UI noise
            "div[aria-hidden='true'][class*='adslot']"    # Hidden adslot-style blocks
        ]
    }
} 