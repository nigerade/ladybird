/*
 * Copyright (c) 2026-present, the Ladybird developers.
 *
 * SPDX-License-Identifier: BSD-2-Clause
 */

#pragma once

#include <AK/StringView.h>

namespace WebView {

// FIXME: Move these to an HTML file in Base/res/ladybird.

constexpr inline auto ERROR_HTML_HEADER = R"~~~(
<!doctype html>
<html lang="en">
    <head>
        <meta charset="UTF-8" />
        <title>Error!</title>
{}
        <style>
            :root {{
                color-scheme: light dark;
                font-family: system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
                --bg-color: #e0e5ec;
                --text-color: #4a5568;
                --shadow-light: #ffffff;
                --shadow-dark: #a3b1c6;
                --accent-color: #ef4444;
            }}
            @media (prefers-color-scheme: dark) {{
                :root {{
                    --bg-color: #1a202c;
                    --text-color: #cbd5e0;
                    --shadow-light: #2d3748;
                    --shadow-dark: #10141b;
                    --accent-color: #f87171;
                }}
            }}
            body {{
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                min-height: 100vh;
                box-sizing: border-box;
                margin: 0;
                padding: 1rem;
                text-align: center;
                background-color: var(--bg-color);
                color: var(--text-color);
            }}
            .card {{
                padding: 3rem;
                border-radius: 20px;
                background: var(--bg-color);
                box-shadow: 9px 9px 16px var(--shadow-dark), -9px -9px 16px var(--shadow-light);
                display: flex;
                flex-direction: column;
                align-items: center;
                gap: 1.5rem;
                max-width: 600px;
                width: 100%;
            }}
            header {{
                display: flex;
                flex-direction: column;
                align-items: center;
                gap: 1rem;
            }}
            svg {{
                height: 80px;
                width: auto;
                stroke: var(--accent-color);
                fill: none;
                stroke-width: 1.5;
                stroke-linecap: round;
                stroke-linejoin: round;
                filter: drop-shadow(4px 4px 6px var(--shadow-dark));
            }}
            h1 {{
                margin: 0;
                font-size: 1.75rem;
                font-weight: 600;
                color: var(--text-color);
            }}
            p {{
                font-size: 1.1rem;
                color: var(--text-color);
                opacity: 0.9;
                margin: 0;
            }}
            a {{
                color: var(--accent-color);
                text-decoration: none;
                font-weight: 500;
            }}
            a:hover {{
                text-decoration: underline;
            }}
            details {{
                text-align: left;
                width: 100%;
                background: var(--bg-color);
                padding: 1rem;
                border-radius: 12px;
                box-shadow: inset 4px 4px 8px var(--shadow-dark), inset -4px -4px 8px var(--shadow-light);
                margin-top: 1rem;
                box-sizing: border-box;
            }}
            summary {{
                cursor: pointer;
                font-weight: 500;
                outline: none;
                color: var(--text-color);
            }}
            button {{
                margin-top: 2rem;
                padding: 0.75rem 2rem;
                font-size: 1.1rem;
                font-weight: 600;
                color: var(--text-color);
                background: var(--bg-color);
                border: none;
                border-radius: 50px;
                box-shadow: 6px 6px 10px var(--shadow-dark), -6px -6px 10px var(--shadow-light);
                cursor: pointer;
                transition: all 0.2s ease;
                font-family: inherit;
            }}
            button:hover {{
                box-shadow: 4px 4px 8px var(--shadow-dark), -4px -4px 8px var(--shadow-light);
                transform: translateY(2px);
            }}
            button:active {{
                box-shadow: inset 4px 4px 8px var(--shadow-dark), inset -4px -4px 8px var(--shadow-light);
            }}
        </style>
    </head>
    <body>
        <div class="card">
            <header>
                {}
                <h1>{}</h1>
            </header>
)~~~"sv;

// Declaring an icon prevents the spec's fallback /favicon.ico fetch. The empty
// data URL is local and intentionally does not decode as an icon.
constexpr inline auto NO_FALLBACK_FAVICON_LINK = R"~~~(
        <link rel="icon" href="data:," />
)~~~"sv;

constexpr inline auto ERROR_HTML_FOOTER = R"~~~(
        </div>
    </body>
    </html>
)~~~"sv;

constexpr inline auto ERROR_SVG = R"~~~(
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 17.5 21.5">
        <path d="M11.75.75h-9c-1.1 0-2 .9-2 2v16c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2v-13l-5-5z" />
        <path d="M10.75.75v4c0 1.1.9 2 2 2h4M5.75 9.75v2M11.75 9.75v2M5.75 16.75c1-2.67 5-2.67 6 0" />
    </svg>
)~~~"sv;

constexpr inline auto CRASH_ERROR_SVG = R"~~~(
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
        <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-2h2v2zm0-4h-2V7h2v6z" />
    </svg>
)~~~"sv;

}
