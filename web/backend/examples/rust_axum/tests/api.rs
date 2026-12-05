use std::{collections::HashMap, sync::Arc};

use axum::{
    body::Body,
    http::{Request, StatusCode},
};
use crypto_common::getrandom::SysRng;
use http_body_util::BodyExt;
use jsonwebtoken::{Algorithm, DecodingKey, EncodingKey, Header, encode};
use rsa::{
    PrivateKey,
    pkcs1::{EncodeRsaPrivateKey, EncodeRsaPublicKey},
};
use rust_axum::{AppState, AuthConfig, InvoiceOut, MemoryStore, app};
use serde_json::{Value, json};
use tower::ServiceExt;

const ISS: &str = "https://kc.example.com/realms/acme";
const AUD: &str = "billing-api";

fn setup() -> (axum::Router, impl Fn(&str, &str) -> String) {
    let private = PrivateKey::new(&mut SysRng, 2048).unwrap();
    let public_der = private.to_public_key().to_pkcs1_der().unwrap();
    let private_der = private.to_pkcs1_der().unwrap();
    let enc = EncodingKey::from_rsa_der(private_der.as_bytes());

    let inv = |id, owner: &str| InvoiceOut { id, title: format!("#{id}"), amount: 1.0, owner_sub: owner.into() };
    let state = AppState {
        store: Arc::new(MemoryStore(HashMap::from([(1, inv(1, "alice")), (2, inv(2, "bob"))]))),
        auth: Arc::new(AuthConfig::new(DecodingKey::from_rsa_der(public_der.as_bytes()), ISS, AUD)),
    };
    let sign = move |sub: &str, aud: &str| {
        let exp = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_secs()
            + 60;
        let claims = json!({"sub": sub, "iss": ISS, "aud": aud, "exp": exp});
        encode(&Header::new(Algorithm::RS256), &claims, &enc).unwrap()
    };
    (app(state), sign)
}

async fn get(app: &axum::Router, uri: &str, token: Option<&str>) -> (StatusCode, Vec<u8>) {
    let mut req = Request::get(uri);
    if let Some(t) = token {
        req = req.header("Authorization", format!("Bearer {t}"));
    }
    let res = app.clone().oneshot(req.body(Body::empty()).unwrap()).await.unwrap();
    let status = res.status();
    (status, res.into_body().collect().await.unwrap().to_bytes().to_vec())
}

#[tokio::test]
async fn invoice_access() {
    let (app, sign) = setup();
    let alice = sign("alice", AUD);

    assert_eq!(get(&app, "/invoices/1", None).await.0, StatusCode::UNAUTHORIZED);
    assert_eq!(get(&app, "/invoices/1", Some(&sign("alice", "mail-api"))).await.0, StatusCode::UNAUTHORIZED);

    let (status, body) = get(&app, "/invoices/1", Some(&alice)).await;
    assert_eq!(status, StatusCode::OK);
    let body: Value = serde_json::from_slice(&body).unwrap();
    assert_eq!(body["id"], 1);
    assert!(body.get("owner_sub").is_none(), "owner_sub не должен утекать в ответ");

    assert_eq!(get(&app, "/invoices/2", Some(&alice)).await.0, StatusCode::NOT_FOUND); // IDOR
    assert_eq!(get(&app, "/invoices/abc", Some(&alice)).await.0, StatusCode::BAD_REQUEST);
}

#[tokio::test]
async fn openapi_has_operation_id() {
    let (app, _) = setup();
    let (_, body) = get(&app, "/openapi.json", None).await;
    let spec: Value = serde_json::from_slice(&body).unwrap();
    assert_eq!(spec["paths"]["/invoices/{id}"]["get"]["operationId"], "getInvoiceById");
    assert!(spec["components"]["securitySchemes"]["bearer_auth"].is_object());
}
