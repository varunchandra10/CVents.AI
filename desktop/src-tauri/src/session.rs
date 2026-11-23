// session.rs — CVents.AI
// Cryptographically random session token generator for IPC authentication.

use uuid::Uuid;

/// Generates a cryptographically random UUID v4 session token.
/// Used to authenticate Tauri Webview requests to the local FastAPI backend.
pub fn generate_session_token() -> String {
    Uuid::new_v4().to_string()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_session_token_format() {
        let token = generate_session_token();
        assert_eq!(token.len(), 36);
        assert!(Uuid::parse_str(&token).is_ok());
    }
}
