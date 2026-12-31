"""Serve the same ES modules as Home Assistant without any external requests."""

from pathlib import Path
from urllib.parse import urlsplit

SIZES = [(320, 568), (360, 740), (844, 390), (1080, 820)]


def visible_match(scope):
    """Read what each user sees before choosing a candidate."""
    result = scope.locator(".fi-result")
    result.wait_for(state="visible")
    return {
        "stats": result.locator(".fi-stat").all_text_contents(),
        # Compare the recommendation, excluding the different native actions
        # (assign to a draft in Tapo or copy/review a catalog label in HAIR).
        "suggestions": result.locator(".fi-flow").evaluate_all(r"""rows => rows.map(row=>{
            const copy=row.cloneNode(true);
            copy.querySelectorAll('button').forEach(b=>b.remove());
            return copy.textContent.trim().replace(/\s+/g,' ');
        })"""),
        "profiles": result.locator("option").all_text_contents(),
        "name": result.locator(".profile").all_text_contents(),
    }


def load_panel(page, module):
    def serve(route):
        name = Path(urlsplit(route.request.url).path).name
        route.fulfill(
            path=str(module.parent / name),
            content_type="text/javascript",
            headers={"Access-Control-Allow-Origin": "*"},
        )

    page.route("https://tapo.invalid/frontend/*", serve)
    page.add_script_tag(url="https://tapo.invalid/frontend/" + module.name, type="module")
    page.wait_for_function("!!customElements.get('tapo-ir-setup')")
