"""Optional examples for dbc, DMC, and host-owned/enterprise DDK shells."""

from __future__ import annotations

from dash import Dash, html

from dash_streams import LogStream

app = Dash(__name__)

try:
    import dash_bootstrap_components as dbc

    dbc_shell = dbc.Card(
        dbc.CardBody(
            LogStream(
                id="dbc-log",
                url="/stream/logs",
                className="dbc-stream",
                style={"height": "300px"},
                theme={"accent": "var(--bs-primary)", "background": "var(--bs-body-bg)"},
            )
        )
    )
except ImportError:
    dbc_shell = html.Div(
        "Install 'dash-bootstrap-components' to render the dbc example.",
        className="dash-streams-optional-example",
    )

try:
    import dash_mantine_components as dmc

    dmc_shell = dmc.Paper(
        LogStream(
            id="dmc-log",
            url="/stream/logs",
            className="dmc-stream",
            style={"height": "300px"},
            theme={
                "accent": "var(--mantine-primary-color-filled)",
                "background": "var(--mantine-color-body)",
                "foreground": "var(--mantine-color-text)",
            },
        ),
        p="md",
        withBorder=True,
    )
except ImportError:
    dmc_shell = html.Div(
        "Install 'dash-mantine-components' to render the DMC example.",
        className="dash-streams-optional-example",
    )

# DDK is enterprise/licensed. This example intentionally uses only its host classes,
# CSS variables, and standard Dash layouts; no proprietary package is required.
ddk_shell = html.Div(
    LogStream(
        id="ddk-log",
        url="/stream/logs",
        className="ddk-card ddk-stream",
        style={"height": "300px"},
        theme={
            "accent": "var(--ddk-accent)",
            "background": "var(--ddk-background)",
            "foreground": "var(--ddk-foreground)",
            "border": "var(--ddk-border)",
        },
    ),
    className="ddk-panel",
)

app.layout = html.Div(
    [
        html.H2("dash-streams design-system compatibility"),
        html.Div(dbc_shell),
        html.Div(dmc_shell),
        html.Div(ddk_shell),
    ],
)


if __name__ == "__main__":
    app.run(debug=True)
