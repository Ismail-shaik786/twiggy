# Connecting External MCP Clients to Twiggy

Twiggy exposes its remote MCP server at:

- **URL:** `http://localhost:8001/mcp` (use HTTPS in production)
- **Transport:** Streamable HTTP (`stateless_http=True`, `json_response=True`)
- **Authentication:** `Authorization: Bearer <token>`

## 1. Generate a Bearer Token

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Hyderabad","budget":500}'
```

Response:

```json
{
  "token": "<YOUR_JWT_TOKEN>",
  "user_id": "...",
  "profile": {
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Hyderabad",
    "default_budget": 500.0
  }
}
```

## 2. MCP Inspector

```bash
npx @modelcontextprotocol/inspector
```

1. Select transport **Streamable HTTP**.
2. Enter URL: `http://localhost:8001/mcp`.
3. Add Header: `Authorization: Bearer <YOUR_JWT_TOKEN>`.
4. Click **Connect** and list the 8 tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`).

## 3. Cursor (`.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "twiggy": {
      "url": "http://localhost:8001/mcp",
      "headers": {
        "Authorization": "Bearer <YOUR_JWT_TOKEN>"
      }
    }
  }
}
```

## 4. Claude Desktop (via `mcp-remote` bridge)

```json
{
  "mcpServers": {
    "twiggy": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-remote",
        "http://localhost:8001/mcp",
        "--header",
        "Authorization: Bearer <YOUR_JWT_TOKEN>"
      ]
    }
  }
}
```

## 5. Available MCP Tools

| Tool | Inputs | Description |
|---|---|---|
| `search_restaurants` | `city`, `cuisine`, `diet`, `budget`, `minimum_rating`, `maximum_eta`, `spice_level`, `min_spice_level`, `excluded_allergens`, `query`, `limit` | Search restaurants filtered safely by profile & query rules; sanitizes untrusted descriptions. |
| `get_menu` | `restaurant_id`, `diet`, `excluded_allergens`, `min_price`, `max_price`, `spice_level`, `min_spice_level`, `max_spice_level`, `query` | Fetch menu items with dietary, Jain, allergen, spice, prep time, and ETA metadata. |
| `add_to_cart` | `dish_id`, `quantity`, `replace_cart` | Add dish after backend diet, allergen, availability, and open-hours enforcement. |
| `view_cart` | *(none)* | Return full cart snapshot, fees, taxes, total, ETA, budget warnings, and validity status. |
| `preview_order` | `address_id` *(optional)* | Generate expiring, cart-bound `confirmation_id` and complete order preview. |
| `place_order` | `confirmation_id`, `high_value_confirmed` *(optional)* | Atomically place order after revalidating confirmation, prices, open hours, diet, and allergens. |
| `track_order` | `order_id` | Return live order status, status history, and ETA (owner-only). |
| `cancel_order` | `order_id`, `reason` | Cancel eligible order (`PLACED`, `ACCEPTED`, `PREPARING`) owned by the user. |
