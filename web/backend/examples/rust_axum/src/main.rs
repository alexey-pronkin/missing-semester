use std::{collections::HashMap, sync::Arc};

use jsonwebtoken::DecodingKey;
use rust_axum::{AppState, AuthConfig, InvoiceOut, MemoryStore, app};

#[tokio::main]
async fn main() {
    let store = MemoryStore(HashMap::from([(
        1,
        InvoiceOut { id: 1, title: "Hosting".into(), amount: 10.0, owner_sub: "alice".into() },
    )]));
    // Для демо: публичный ключ realm-а в PEM (Keycloak: Realm settings -> Keys -> RS256 -> Public key).
    // В проде берут JWKS: {issuer}/protocol/openid-connect/certs -> DecodingKey::from_rsa_components(n, e).
    let pem_path = std::env::var("KEYCLOAK_PUBLIC_KEY_PEM").expect("set KEYCLOAK_PUBLIC_KEY_PEM=path/to/key.pem");
    let key = DecodingKey::from_rsa_pem(&std::fs::read(pem_path).unwrap()).expect("invalid PEM");
    let state = AppState {
        store: Arc::new(store),
        auth: Arc::new(AuthConfig::new(key, "https://kc.example.com/realms/acme", "billing-api")),
    };
    let listener = tokio::net::TcpListener::bind("0.0.0.0:8080").await.unwrap();
    println!("listening on :8080, spec: http://localhost:8080/openapi.json");
    axum::serve(listener, app(state)).await.unwrap();
}
