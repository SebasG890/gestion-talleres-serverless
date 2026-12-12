// Valores PÚBLICOS de Cognito (no son secretos). Cópialos de los outputs de la pila:
//   WorkshopsCognitoDomain    -> cognitoDomain
//   WorkshopsUserPoolClientId -> clientId
// No hay client secret: el cliente se creó con GenerateSecret: false y se usa PKCE.
export const CONFIG = {
  cognitoDomain: "https://workshops-485237569034.auth.us-east-1.amazoncognito.com",
  clientId: "653iiep5ctgmhpkeg7vef652k2",
  scopes: "openid email profile",
  apiBase: "/api",
  // Deben coincidir con CallbackURLs y LogoutURLs del cliente en template.yaml
  redirectUri: `${window.location.origin}/callback.html`,
  logoutUri: `${window.location.origin}/`,
};
