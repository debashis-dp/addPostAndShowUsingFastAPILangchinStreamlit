#from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from dotenv import load_dotenv
import os
import json
import tools as tool_module
import streamlit as st

load_dotenv()

#Connecting to OpenAI LLM.
llm = ChatGoogleGenerativeAI(
    api_key=os.getenv("GEMINI_API_KEY"),
    model="gemini-3.5-flash-lite",
    temperature=0
)
print("OpenAI Connected")

# Discover all LangChain tools declared in tools.py, so new tools are bound
# automatically without editing this agent file.
available_tools = [
    value
    for value in vars(tool_module).values()
    if hasattr(value, "name") and hasattr(value, "invoke")
]
llm_with_tools = llm.bind_tools(available_tools)
list_tools = {available_tool.name: available_tool for available_tool in available_tools}
#ChatLoop 
st.title('User assistant')
if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if "table" in message:
            st.dataframe(message["table"], use_container_width=True, hide_index=True)

chat_submission = st.chat_input(
    "Message or attach an Excel file to create users",
    accept_file=True,
    file_type=["xlsx"],
)
if chat_submission:
    if chat_submission.files:
        uploaded_names = ", ".join(uploaded_file.name for uploaded_file in chat_submission.files)
        st.session_state.messages.append({
            "role": "user",
            "content": f"Uploaded Excel file(s): {uploaded_names}",
        })
        import_results = []
        for uploaded_file in chat_submission.files:
            import_result = tool_module.create_users_from_excel(uploaded_file.getvalue())
            import_results.append(f"**{uploaded_file.name}:** {import_result}")
        st.session_state.messages.append({
            "role": "assistant",
            "content": "\n\n".join(import_results),
        })
    else:
        user_input = chat_submission.text.strip()
        if not user_input:
            st.stop()
        st.session_state.messages.append({"role": "user", "content": user_input})
        assistant_table = None
        if user_input.lower() == "exit":
            assistant_reply = "Goodbye."
        else:
            system_prompt = """You are a general assistant that can use the tools provided
to you. Choose a tool when the user's request matches its description, and
follow that tool's instructions for interpreting the request and handling
missing information. Never invent values for missing arguments. If a tool
reports missing information or an error, explain that result to the user. Do
not claim an action succeeded unless the tool reports success."""
            conversation = [SystemMessage(content=system_prompt)]
            for message in st.session_state.messages:
                if message["role"] == "user":
                    conversation.append(HumanMessage(content=message["content"]))
                else:
                    conversation.append(AIMessage(content=message["content"]))

            responses = llm_with_tools.invoke(conversation)
            if responses.tool_calls:
                tool_results = []
                assistant_table = None
                for tool_call in responses.tool_calls:
                    tool_name = tool_call["name"]
                    tool_args = tool_call["args"]
                    print("Agent is Using :", tool_name)
                    print("Arguments List are :", tool_args)
                    result = list_tools[tool_name].invoke(tool_args)
                    if tool_name == "get_users":
                        try:
                            assistant_table = json.loads(result)
                            tool_results.append(
                                f"Retrieved {len(assistant_table)} user(s)."
                                if assistant_table else "No users found."
                            )
                        except (TypeError, json.JSONDecodeError):
                            tool_results.append(f"**{tool_name}:** {result}")
                    else:
                        tool_results.append(f"**{tool_name}:** {result}")
                assistant_reply = "\n\n".join(tool_results)
            else:
                assistant_reply = str(responses.content)
                assistant_table = None

        assistant_message = {
            "role": "assistant",
            "content": assistant_reply,
        }
        if assistant_table is not None:
            assistant_message["table"] = assistant_table
        st.session_state.messages.append(assistant_message)
    st.rerun()
