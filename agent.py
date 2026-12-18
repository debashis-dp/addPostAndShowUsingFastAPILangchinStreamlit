from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
import os
from tools import *
import streamlit as st

load_dotenv()

#Connecting to OpenAI LLM.
llm = ChatOpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    model="gpt-4.1-mini",
    temperature=0
)
print("OpenAI Connected")

#Binding the tools with llm.
llm_with_tools = llm.bind_tools([create_user,update_user,delete_user,get_users,get_monthly_wastage_summary])
list_tools = {
     "create_user":create_user,
     "update_user":update_user,
     "delete_user":delete_user,
     "get_users":get_users,
     "get_monthly_wastage_summary":get_monthly_wastage_summary
}
#ChatLoop 
st.title('Add/edit/delete user bot')
user_input = st.chat_input('')
if user_input:
    if user_input.lower()=='exit':
        print("Agent: Bye Bye")
        exit(0)
    responses = llm_with_tools.invoke(user_input)
    #We need to check whether AI is using our defined tools or not
    if responses.tool_calls:
        toolName = responses.tool_calls[0]['name']
        toolArgs = responses.tool_calls[0]['args']
        print("Agent is Using :",toolName)
        print("Arguments List are :",toolArgs)
        #if toolName == "addNewUsers":
            #result = addNewUsers.invoke(toolArgs)
        #elif toolName == "getAllUsers":
            #result = getAllUsers.invoke(toolArgs)
        #elif toolName == "getUser":
                    #result = getUser.invoke(toolArgs)
        result = list_tools[toolName].invoke(toolArgs)
        st.write(result)
    else:
        st.write("Agent: Sorry I can only help with Database Crud Assistance")