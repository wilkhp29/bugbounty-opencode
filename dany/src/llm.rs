use anyhow::{Context, Result, bail};
use reqwest::blocking::Client;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::{env, time::Duration};
use url::Url;

#[derive(Clone)]
pub struct LlmClient {
    base_url: String,
    model: String,
    api_key: Option<String>,
    client: Client,
}

#[derive(Debug)]
pub struct LlmReply {
    pub configured_model: String,
    pub served_model: Option<String>,
    pub content: String,
}

#[derive(Serialize)]
struct Message<'a> { role: &'a str, content: &'a str }

#[derive(Serialize)]
struct ChatRequest<'a> {
    model: &'a str,
    messages: [Message<'a>; 2],
    temperature: f32,
    max_tokens: u32,
    response_format: Value,
}

#[derive(Deserialize)]
struct ChatResponse {
    model: Option<String>,
    choices: Vec<Choice>,
}
#[derive(Deserialize)]
struct Choice { message: ChoiceMessage }
#[derive(Deserialize)]
struct ChoiceMessage { content: Option<String> }

impl LlmClient {
    pub fn from_env() -> Result<Self> {
        let raw=env::var("DANY_LLM_BASE_URL").unwrap_or_else(|_|"http://127.0.0.1:20128/v1".into());
        let url=Url::parse(&raw).context("DANY_LLM_BASE_URL must be an absolute HTTP(S) URL")?;
        let local = matches!(url.host_str(), Some("localhost" | "127.0.0.1" | "[::1]"));
        if !(url.scheme() == "https" || (local && url.scheme() == "http"))
            || url.host_str().is_none() || !url.username().is_empty()
            || url.password().is_some() || url.query().is_some() || url.fragment().is_some()
        {
            bail!("Use HTTPS or local HTTP without credentials, query or fragment")
        }
        let model=env::var("DANY_LLM_MODEL").unwrap_or_else(|_|"nexo-free-hacking".into());
        if model.trim().is_empty(){bail!("DANY_LLM_MODEL cannot be empty")}
        let api_key=env::var("DANY_LLM_API_KEY").ok().filter(|k|!k.trim().is_empty());
        let builder = Client::builder().redirect(reqwest::redirect::Policy::none());
        let builder = if local { builder.no_proxy() } else { builder };
        let client = builder.connect_timeout(Duration::from_secs(5))
            .timeout(Duration::from_secs(120)).build()?;
        Ok(Self{base_url:url.as_str().trim_end_matches('/').into(),model,api_key,client})
    }

    pub fn complete_json(&self,system:&str,user:&str,max_tokens:u32)->Result<LlmReply>{
        if crate::private_or_transcript(user) || crate::private_or_transcript(system) {
            bail!("Envio bloqueado: conteúdo sensível ou transcrição de ferramenta.");
        }
        let request=ChatRequest{
            model:&self.model,
            messages:[Message{role:"system",content:system},Message{role:"user",content:user}],
            temperature:0.1,
            max_tokens,
            response_format:json!({"type":"json_object"}),
        };
        let mut call=self.client.post(format!("{}/chat/completions",self.base_url)).json(&request);
        if let Some(key)=&self.api_key { call=call.bearer_auth(key); }
        let response=call.send().context("9Router chat request failed")?;
        let status=response.status();
        if !status.is_success(){bail!("9Router returned HTTP {status}")}
        let parsed: ChatResponse = response.json()
            .map_err(|_| anyhow::anyhow!("Invalid chat-completions response"))?;
        let content=parsed.choices.into_iter().next().and_then(|c|c.message.content).context("9Router returned no message content")?;
        if crate::private_or_transcript(&content) {
            bail!("Conteúdo do modelo bloqueado por privacidade ou transcrição de ferramenta.");
        }
        Ok(LlmReply{configured_model:self.model.clone(),served_model:parsed.model,content})
    }
}

pub fn extract_json_object(input:&str)->Result<Value>{
    let trimmed=input.trim();
    let clean=if let Some(rest)=trimmed.strip_prefix("```json") {rest.strip_suffix("```").unwrap_or(rest).trim()} else if let Some(rest)=trimmed.strip_prefix("```") {rest.strip_suffix("```").unwrap_or(rest).trim()} else {trimmed};
    let value:Value=serde_json::from_str(clean).context("model output was not valid JSON")?;
    if !value.is_object(){bail!("model output must be a JSON object")}
    Ok(value)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn accepts_json_object_and_fenced_json(){
        assert_eq!(extract_json_object("{\"ok\":true}").unwrap()["ok"],true);
        assert_eq!(extract_json_object("```json\n{\"ok\":true}\n```").unwrap()["ok"],true);
    }
    #[test]
    fn rejects_non_json_and_non_object_output(){
        assert!(extract_json_object("not json").is_err());
        assert!(extract_json_object("[1,2]").is_err());
    }
}
