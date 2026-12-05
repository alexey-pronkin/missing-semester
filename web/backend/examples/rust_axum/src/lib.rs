//! GET /invoices/{id}: JWT -> защита от IDOR -> OpenAPI для Orval.
//! Аналог FastAPI-эндпоинта на Rust: Axum (экстракторы ~ Depends) + Utoipa (OpenAPI).

use std::{collections::HashMap, sync::Arc};

use axum::{
    Json, Router,
    extract::{FromRef, FromRequestParts, Path, State},
    http::{StatusCode, header::AUTHORIZATION, request::Parts},
    routing::get,
};
use jsonwebtoken::{Algorithm, DecodingKey, Validation, decode};
use serde::{Deserialize, Serialize};
use utoipa::{
    Modify, OpenApi, ToSchema,
    openapi::security::{HttpAuthScheme, HttpBuilder, SecurityScheme},
};

// ---------- домен ----------

#[derive(Clone, Serialize, ToSchema)]
pub struct InvoiceOut {
    pub id: i32,
    pub title: String,
    pub amount: f64,
    #[serde(skip)]
    pub owner_sub: String,
}

/// "Порт" хранилища. В проде — PgPool + sqlx (см. заметку), здесь in-memory.
pub trait InvoiceStore: Send + Sync {
    /// SELECT ... WHERE id = $1 AND owner_sub = $2
    fn get_for_owner(&self, id: i32, owner_sub: &str) -> Option<InvoiceOut>;
}

pub struct MemoryStore(pub HashMap<i32, InvoiceOut>);

impl InvoiceStore for MemoryStore {
    fn get_for_owner(&self, id: i32, owner_sub: &str) -> Option<InvoiceOut> {
        self.0.get(&id).filter(|inv| inv.owner_sub == owner_sub).cloned()
    }
}

// ---------- состояние (DI) ----------

#[derive(Clone)]
pub struct AppState {
    pub store: Arc<dyn InvoiceStore>,
    pub auth: Arc<AuthConfig>,
}

pub struct AuthConfig {
    pub key: DecodingKey,
    pub validation: Validation,
}

impl AuthConfig {
    pub fn new(key: DecodingKey, issuer: &str, audience: &str) -> Self {
        let mut validation = Validation::new(Algorithm::RS256); // белый список алгоритмов
        validation.set_issuer(&[issuer]);
        validation.set_audience(&[audience]);
        validation.set_required_spec_claims(&["exp", "iss", "aud", "sub"]);
        Self { key, validation }
    }
}

impl FromRef<AppState> for Arc<AuthConfig> {
    fn from_ref(state: &AppState) -> Self {
        state.auth.clone()
    }
}

// ---------- экстрактор пользователя = Depends(get_current_user) ----------

#[derive(Deserialize)]
struct Claims {
    sub: String,
}

pub struct CurrentUser {
    pub sub: String,
}

impl<S> FromRequestParts<S> for CurrentUser
where
    Arc<AuthConfig>: FromRef<S>,
    S: Send + Sync,
{
    type Rejection = StatusCode;

    async fn from_request_parts(parts: &mut Parts, state: &S) -> Result<Self, Self::Rejection> {
        let auth = Arc::<AuthConfig>::from_ref(state);
        let token = parts
            .headers
            .get(AUTHORIZATION)
            .and_then(|v| v.to_str().ok())
            .and_then(|v| v.strip_prefix("Bearer "))
            .ok_or(StatusCode::UNAUTHORIZED)?;
        let data = decode::<Claims>(token, &auth.key, &auth.validation)
            .map_err(|_| StatusCode::UNAUTHORIZED)?;
        Ok(CurrentUser { sub: data.claims.sub })
    }
}

// ---------- хендлер ----------

#[utoipa::path(
    get,
    path = "/invoices/{id}",
    operation_id = "getInvoiceById",
    tag = "invoices",
    params(("id" = i32, Path, description = "ID счёта")),
    responses(
        (status = 200, description = "Счёт найден", body = InvoiceOut),
        (status = 401, description = "Нет или невалидный токен"),
        (status = 404, description = "Счёт не найден или чужой")
    ),
    security(("bearer_auth" = []))
)]
pub async fn get_invoice(
    State(state): State<AppState>, // DI хранилища
    user: CurrentUser,             // DI пользователя; невалидный JWT -> 401 до входа в функцию
    Path(id): Path<i32>,
) -> Result<Json<InvoiceOut>, StatusCode> {
    state
        .store
        .get_for_owner(id, &user.sub)
        .map(Json)
        .ok_or(StatusCode::NOT_FOUND) // чужой = несуществующий (IDOR)
}

// ---------- OpenAPI ----------

struct SecurityAddon;

impl Modify for SecurityAddon {
    fn modify(&self, openapi: &mut utoipa::openapi::OpenApi) {
        let components = openapi.components.get_or_insert_with(Default::default);
        components.add_security_scheme(
            "bearer_auth",
            SecurityScheme::Http(
                HttpBuilder::new()
                    .scheme(HttpAuthScheme::Bearer)
                    .bearer_format("JWT")
                    .build(),
            ),
        );
    }
}

#[derive(OpenApi)]
#[openapi(paths(get_invoice), components(schemas(InvoiceOut)), modifiers(&SecurityAddon))]
pub struct ApiDoc;

pub fn app(state: AppState) -> Router {
    Router::new()
        .route("/invoices/{id}", get(get_invoice)) // axum 0.8: {id}, а не :id
        .route("/openapi.json", get(|| async { Json(ApiDoc::openapi()) }))
        .with_state(state)
}
