"""
Interactive Plotly Dash dashboard for trend visualization.
"""

import dash
from dash import dcc, html, Input, Output, callback
import dash_bootstrap_components as dbc
import plotly.graph_objs as go
import plotly.express as px
from datetime import datetime, timedelta
import pandas as pd
from loguru import logger

from ..database import get_session, TrendPattern, TrendAlert, ExtractedTrend


class TrendDashboard:
    """Interactive dashboard for trend monitoring"""

    def __init__(self, port: int = 8050):
        self.port = port
        self.app = dash.Dash(
            __name__,
            external_stylesheets=[dbc.themes.DARKLY],
            title="National News Predictor",
        )
        self._setup_layout()
        self._setup_callbacks()

    def _setup_layout(self):
        """Setup dashboard layout"""
        self.app.layout = dbc.Container(
            [
                dbc.Row(
                    [
                        dbc.Col(
                            [
                                html.H1(
                                    "🔮 National News Trend Predictor",
                                    className="text-center mb-4",
                                ),
                                html.P(
                                    "Predicting national trends from local news patterns",
                                    className="text-center text-muted mb-4",
                                ),
                            ]
                        )
                    ]
                ),
                # Auto-refresh
                dcc.Interval(
                    id="interval-component",
                    interval=60 * 1000,  # Update every minute
                    n_intervals=0,
                ),
                # Stats cards
                dbc.Row(
                    [
                        dbc.Col(
                            dbc.Card(
                                [
                                    dbc.CardBody(
                                        [
                                            html.H4(
                                                id="active-trends-count",
                                                className="text-info",
                                            ),
                                            html.P("Active Trends"),
                                        ]
                                    )
                                ],
                                className="mb-4",
                            ),
                            width=3,
                        ),
                        dbc.Col(
                            dbc.Card(
                                [
                                    dbc.CardBody(
                                        [
                                            html.H4(
                                                id="alerts-count", className="text-warning"
                                            ),
                                            html.P("Active Alerts"),
                                        ]
                                    )
                                ],
                                className="mb-4",
                            ),
                            width=3,
                        ),
                        dbc.Col(
                            dbc.Card(
                                [
                                    dbc.CardBody(
                                        [
                                            html.H4(
                                                id="articles-count",
                                                className="text-success",
                                            ),
                                            html.P("Articles (24h)"),
                                        ]
                                    )
                                ],
                                className="mb-4",
                            ),
                            width=3,
                        ),
                        dbc.Col(
                            dbc.Card(
                                [
                                    dbc.CardBody(
                                        [
                                            html.H4(
                                                id="cities-count", className="text-primary"
                                            ),
                                            html.P("Cities Tracked"),
                                        ]
                                    )
                                ],
                                className="mb-4",
                            ),
                            width=3,
                        ),
                    ]
                ),
                # Alerts section
                dbc.Row(
                    [
                        dbc.Col(
                            [
                                html.H3("🚨 Active Alerts", className="mb-3"),
                                html.Div(id="alerts-list"),
                            ],
                            width=12,
                        )
                    ],
                    className="mb-4",
                ),
                # Charts
                dbc.Row(
                    [
                        dbc.Col(
                            [
                                html.H3("📊 Top Trends by Score", className="mb-3"),
                                dcc.Graph(id="trends-bar-chart"),
                            ],
                            width=6,
                        ),
                        dbc.Col(
                            [
                                html.H3("🗺️ Geographic Spread", className="mb-3"),
                                dcc.Graph(id="geo-map"),
                            ],
                            width=6,
                        ),
                    ],
                    className="mb-4",
                ),
                dbc.Row(
                    [
                        dbc.Col(
                            [
                                html.H3("📈 Trend Velocity Over Time", className="mb-3"),
                                dcc.Graph(id="velocity-chart"),
                            ],
                            width=12,
                        )
                    ],
                    className="mb-4",
                ),
                dbc.Row(
                    [
                        dbc.Col(
                            [
                                html.H3("🏷️ Trends by Category", className="mb-3"),
                                dcc.Graph(id="category-pie-chart"),
                            ],
                            width=6,
                        ),
                        dbc.Col(
                            [
                                html.H3("⚡ Score Components", className="mb-3"),
                                dcc.Dropdown(
                                    id="trend-selector",
                                    placeholder="Select a trend...",
                                    className="mb-3",
                                ),
                                dcc.Graph(id="score-breakdown"),
                            ],
                            width=6,
                        ),
                    ],
                ),
            ],
            fluid=True,
            className="p-4",
        )

    def _setup_callbacks(self):
        """Setup dashboard callbacks"""

        @self.app.callback(
            [
                Output("active-trends-count", "children"),
                Output("alerts-count", "children"),
                Output("articles-count", "children"),
                Output("cities-count", "children"),
                Output("alerts-list", "children"),
                Output("trends-bar-chart", "figure"),
                Output("geo-map", "figure"),
                Output("velocity-chart", "figure"),
                Output("category-pie-chart", "figure"),
                Output("trend-selector", "options"),
            ],
            [Input("interval-component", "n_intervals")],
        )
        def update_dashboard(n):
            return self._get_dashboard_data()

        @self.app.callback(
            Output("score-breakdown", "figure"), [Input("trend-selector", "value")]
        )
        def update_score_breakdown(trend_name):
            return self._get_score_breakdown(trend_name)

    def _get_dashboard_data(self):
        """Fetch all dashboard data"""
        session = get_session()

        try:
            # Get stats
            active_trends = (
                session.query(TrendPattern)
                .filter(TrendPattern.status.in_(["emerging", "active"]))
                .count()
            )

            active_alerts = (
                session.query(TrendAlert)
                .filter(
                    TrendAlert.created_at >= datetime.utcnow() - timedelta(days=1)
                )
                .count()
            )

            articles_24h = (
                session.query(ExtractedTrend)
                .filter(
                    ExtractedTrend.extracted_at >= datetime.utcnow() - timedelta(days=1)
                )
                .count()
            )

            cities_count = (
                session.query(ExtractedTrend.city).distinct().count()
            )

            # Get recent alerts
            alerts = (
                session.query(TrendAlert)
                .filter(
                    TrendAlert.created_at >= datetime.utcnow() - timedelta(days=7)
                )
                .order_by(TrendAlert.created_at.desc())
                .limit(10)
                .all()
            )

            alerts_html = self._format_alerts(alerts)

            # Get top trends
            top_trends = (
                session.query(TrendPattern)
                .filter(TrendPattern.overall_score > 0)
                .order_by(TrendPattern.overall_score.desc())
                .limit(15)
                .all()
            )

            trends_chart = self._create_trends_bar_chart(top_trends)
            geo_map = self._create_geo_map(top_trends)
            velocity_chart = self._create_velocity_chart()
            category_chart = self._create_category_chart()

            trend_options = [
                {"label": t.trend_name, "value": t.trend_name} for t in top_trends
            ]

            return (
                str(active_trends),
                str(active_alerts),
                str(articles_24h),
                str(cities_count),
                alerts_html,
                trends_chart,
                geo_map,
                velocity_chart,
                category_chart,
                trend_options,
            )

        finally:
            session.close()

    def _format_alerts(self, alerts):
        """Format alerts as HTML cards"""
        if not alerts:
            return html.P("No active alerts", className="text-muted")

        cards = []
        for alert in alerts:
            # Determine alert color based on confidence
            if alert.confidence >= 0.7:
                color = "danger"
            elif alert.confidence >= 0.5:
                color = "warning"
            else:
                color = "info"

            card = dbc.Alert(
                [
                    html.H5(alert.trend_name, className="alert-heading"),
                    html.P(alert.alert_message),
                    html.Hr(),
                    html.P(
                        f"Created: {alert.created_at.strftime('%Y-%m-%d %H:%M')}",
                        className="mb-0 small",
                    ),
                ],
                color=color,
                className="mb-2",
            )
            cards.append(card)

        return html.Div(cards)

    def _create_trends_bar_chart(self, trends):
        """Create bar chart of top trends"""
        if not trends:
            return go.Figure()

        df = pd.DataFrame(
            [
                {
                    "trend": t.trend_name[:40],
                    "score": t.overall_score,
                    "cities": t.num_cities,
                }
                for t in trends
            ]
        )

        fig = px.bar(
            df,
            x="score",
            y="trend",
            orientation="h",
            color="cities",
            color_continuous_scale="Viridis",
            labels={"score": "Overall Score", "trend": "Trend", "cities": "Cities"},
        )

        fig.update_layout(
            template="plotly_dark",
            height=500,
            yaxis={"categoryorder": "total ascending"},
        )

        return fig

    def _create_geo_map(self, trends):
        """Create geographic distribution map"""
        session = get_session()

        try:
            # Get city counts for trends
            city_data = []
            for trend in trends[:5]:  # Top 5 trends
                extracted = (
                    session.query(ExtractedTrend)
                    .filter(ExtractedTrend.trend_name == trend.trend_name)
                    .all()
                )

                for item in extracted:
                    city_data.append(
                        {
                            "city": item.city,
                            "state": item.state,
                            "trend": trend.trend_name[:30],
                        }
                    )

            if not city_data:
                return go.Figure()

            df = pd.DataFrame(city_data)
            city_counts = df.groupby(["state", "trend"]).size().reset_index(name="count")

            fig = px.bar(
                city_counts,
                x="state",
                y="count",
                color="trend",
                labels={"count": "Mentions", "state": "State"},
            )

            fig.update_layout(template="plotly_dark", height=400)

            return fig

        finally:
            session.close()

    def _create_velocity_chart(self):
        """Create velocity chart over time"""
        session = get_session()

        try:
            # Get trends over last 30 days
            thirty_days_ago = datetime.utcnow() - timedelta(days=30)

            trends = (
                session.query(ExtractedTrend)
                .filter(ExtractedTrend.extracted_at >= thirty_days_ago)
                .all()
            )

            if not trends:
                return go.Figure()

            # Group by date
            df = pd.DataFrame(
                [
                    {
                        "date": t.published_at.date(),
                        "trend": t.trend_name,
                    }
                    for t in trends
                ]
            )

            daily_counts = (
                df.groupby("date").size().reset_index(name="count")
            )

            fig = px.line(
                daily_counts,
                x="date",
                y="count",
                labels={"count": "Trend Mentions", "date": "Date"},
            )

            fig.update_layout(template="plotly_dark", height=400)

            return fig

        finally:
            session.close()

    def _create_category_chart(self):
        """Create category distribution pie chart"""
        session = get_session()

        try:
            patterns = (
                session.query(TrendPattern)
                .filter(TrendPattern.status.in_(["emerging", "active"]))
                .all()
            )

            if not patterns:
                return go.Figure()

            df = pd.DataFrame([{"category": p.category} for p in patterns])
            category_counts = df["category"].value_counts().reset_index()
            category_counts.columns = ["category", "count"]

            fig = px.pie(
                category_counts,
                values="count",
                names="category",
                color_discrete_sequence=px.colors.qualitative.Set3,
            )

            fig.update_layout(template="plotly_dark", height=400)

            return fig

        finally:
            session.close()

    def _get_score_breakdown(self, trend_name):
        """Get score breakdown for a specific trend"""
        if not trend_name:
            return go.Figure()

        session = get_session()

        try:
            pattern = (
                session.query(TrendPattern)
                .filter(TrendPattern.trend_name == trend_name)
                .first()
            )

            if not pattern:
                return go.Figure()

            scores = {
                "Velocity": pattern.velocity_score or 0,
                "Geographic Diversity": pattern.geographic_diversity_score or 0,
                "Intensity": pattern.intensity_score or 0,
            }

            fig = go.Figure(
                data=[
                    go.Bar(
                        x=list(scores.keys()),
                        y=list(scores.values()),
                        marker_color=["#FF6B6B", "#4ECDC4", "#45B7D1"],
                    )
                ]
            )

            fig.update_layout(
                template="plotly_dark",
                height=300,
                yaxis_range=[0, 1],
                yaxis_title="Score",
            )

            return fig

        finally:
            session.close()

    def run(self, debug=False):
        """Run the dashboard"""
        logger.info(f"Starting dashboard on port {self.port}...")
        self.app.run_server(debug=debug, host="0.0.0.0", port=self.port)


if __name__ == "__main__":
    dashboard = TrendDashboard()
    dashboard.run(debug=True)
