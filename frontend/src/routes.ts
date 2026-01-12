import {
  index,
  layout,
  prefix,
  type RouteConfig,
  route,
} from "@react-router/dev/routes";

export default [
  index("app/redirect-to-home.tsx"),

  ...prefix("/home", [
    layout("app/home/_layout.tsx", [
      index("app/home/home.tsx"),
      route("/stock/:stockId", "app/home/stock.tsx"),
    ]),
  ]),

  route("/market", "app/market/factor-market.tsx"),


  route("/boardroom", "app/boardroom/boardroom.tsx"),

  // Top-level feature pages (internally use agents)
  route("/news", "app/news.tsx"),
  route("/news/config", "app/news-config.tsx"),
  route("/research", "app/research.tsx"),
  route("/research/config", "app/research-config.tsx"),

  ...prefix("/agent", [
    route("/HiStockAgent/config", "app/histock-config.tsx"),
    route("/FactorAgent/config", "app/factor-config.tsx"),
    route("/:agentName", "app/agent/chat.tsx"),
    route("/:agentName/config", "app/agent/config.tsx"),
  ]),

  ...prefix("/setting", [
    layout("app/setting/_layout.tsx", [
      index("app/setting/models.tsx"),
      route("/general", "app/setting/general.tsx"),

      route("/masters", "app/setting/masters.tsx"),
    ]),
  ]),

  // router for test components
  route("/test", "app/test.tsx"),
] satisfies RouteConfig;
