# ==============================================================
# SECTION 1: IMPORTS
# ==============================================================
from anthropic import Anthropic
from anthropic.types import MessageParam
from typing import cast
import streamlit as st
from streamlit_js_eval import streamlit_js_eval
# ==============================================================
# SECTION 2: APPLICATION CONFIGURATION
# ==============================================================
# Retrieve API credentials and the HAI Proxy URL from
# .streamlit/secrets.toml to avoid hardcoding sensitive information.
API_KEY = st.secrets["ANTHROPIC_API_KEY"]
BASE_URL = st.secrets["ANTHROPIC_BASE_URL"]

# Default Claude model used for interviewing and evaluation.
DEFAULT_MODEL = "claude-sonnet-5-5"

# Maximum number of candidate responses allowed per interview.
MAX_USER_MESSAGES = 3

# Maximum number of tokens Claude can generate per response.
MAX_TOKENS = 4096

# Configure the Streamlit page.
st.set_page_config(
    page_title="AI Interview Assistant",
    page_icon="random"
)

st.title("Claude - AI Interview Assistant")


# ==============================================================
# SECTION 3: SESSION STATE INITIALIZATION
# ==============================================================

# Streamlit reruns the entire Python script whenever a user
# interacts with a widget.
#
# Session state preserves application data across these reruns.
# setdefault() initializes a value only when the key does not exist.

# Indicates whether the candidate has completed the setup form.
st.session_state.setdefault("setup_complete", False)

# Tracks the number of completed candidate responses.
st.session_state.setdefault("user_message_count", 0)

# Indicates whether the interview has been completed.
st.session_state.setdefault("chat_complete", False)

# Indicates whether the candidate has requested feedback.
st.session_state.setdefault("feedback_shown", False)

# Stores the selected Claude model.
st.session_state.setdefault("claude", DEFAULT_MODEL)

# Stores the complete interview conversation.
st.session_state.setdefault("messages", [])

# Stores generated feedback to prevent repeated API calls.
st.session_state.setdefault("feedback", None)


# ==============================================================
# SECTION 4: CALLBACK FUNCTIONS
# ==============================================================

def setup_complete():
    """
    Mark the candidate setup process as complete.
    """
    st.session_state.setup_complete = True


def show_feedback():
    """
    Mark interview feedback as requested.
    """
    st.session_state.feedback_shown = True


# ==============================================================
# SECTION 5: CANDIDATE SETUP SCREEN
# ==============================================================

# Display the setup screen until the candidate starts the interview.
if not st.session_state.setup_complete:

    # ----------------------------------------------------------
    # 5.1: Collect personal information
    # ----------------------------------------------------------

    st.subheader("Personal information", divider="rainbow")

    # Store candidate information in session state so that it
    # remains available throughout the interview.

    st.session_state["name"] = st.text_input(
        label="Name",
        max_chars=None,
        placeholder="Enter your name"
    )

    st.session_state["exp"] = st.text_area(
        label="Experience",
        max_chars=None,
        placeholder="Enter details of your experience"
    )

    st.session_state["skills"] = st.text_area(
        label="Skills",
        max_chars=None,
        placeholder="Enter your skills"
    )

    # ----------------------------------------------------------
    # 5.2: Collect interview preferences
    # ----------------------------------------------------------

    st.subheader(
        "Company name and position",
        divider="rainbow"
    )

    # Arrange seniority level and position selection side by side.
    col1, col2 = st.columns(2)

    with col1:

        # Select the seniority level of the interview.
        st.session_state["level"] = st.radio(
            "Choose level",
            key="visibility",
            options=["Junior", "Mid", "Senior"]
        )

    with col2:

        # Select the position for which the candidate is applying.
        st.session_state["position"] = st.selectbox(
            "Choose position",
            (
                "Business process consultant",
                "Technical consultant",
                "Business analyst"
            )
        )

    # Select the company for which the interview is simulated.
    st.session_state["company"] = st.selectbox(
        "Choose company",
        ("Amazon", "Meta", "SAP", "Spotify")
    )

    # ----------------------------------------------------------
    # 5.3: Start the interview
    # ----------------------------------------------------------

    # Pass the callback function without parentheses.
    # Streamlit executes it only when the button is clicked.
    st.button(
        "Start interview",
        on_click=setup_complete
    )


# ==============================================================
# SECTION 6: AI INTERVIEW SCREEN
# ==============================================================

# Display the interview screen only when:
#   1. Candidate setup is complete.
#   2. Feedback has not been requested.
#   3. The interview is not yet complete.

if (
    st.session_state.setup_complete
    and not st.session_state.feedback_shown
    and not st.session_state.chat_complete
):

    # Ask the candidate to begin with a personal introduction.
    st.info(
        "Let's start with your introduction, including details "
        "that were not provided in the earlier form.",
        icon="🔥"
    )

    # ----------------------------------------------------------
    # 6.1: Initialize the Anthropic client
    # ----------------------------------------------------------

    # Connect to Claude through the locally running HAI Proxy.
    # auth_token sends the API key as a Bearer authorization token.
    claude = Anthropic(
        base_url=BASE_URL,
        auth_token=API_KEY
    )

    # ----------------------------------------------------------
    # 6.2: Define the interviewer's system prompt
    # ----------------------------------------------------------
    system_prompt = f"""
        You are a Senior AI Engineer at
        {st.session_state.company}.

        You will be conducting an interview with
        {st.session_state.name}.

        Candidate information:

        Position: {st.session_state.position}
        Level: {st.session_state.level}
        Experience: {st.session_state.exp}
        Skills: {st.session_state.skills}
    """

    # ----------------------------------------------------------
    # 6.3: Retrieve conversation history
    # ----------------------------------------------------------

    # cast() provides a type hint for PyCharm and other static
    # type checkers. It does not modify the actual list.
    messages = cast(
        list[MessageParam],
        st.session_state.messages
    )

    # ----------------------------------------------------------
    # 6.4: Display previous conversation messages
    # ----------------------------------------------------------

    # Streamlit clears and rebuilds the interface on every rerun.
    # Rendering the stored messages ensures that older messages
    # remain visible to the candidate.

    for message in messages:

        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # ----------------------------------------------------------
    # 6.5: Accept candidate responses
    # ----------------------------------------------------------

    # Allow the candidate to submit responses until the
    # configured interview message limit is reached.

    if st.session_state.user_message_count < MAX_USER_MESSAGES:

        if prompt := st.chat_input("Enter your interview response"):

            # Save the candidate's response in conversation history.
            messages.append({
                "role": "user",
                "content": prompt
            })

            # Display the candidate's response in the chat interface.
            with st.chat_message("user"):
                st.markdown(prompt)

            # --------------------------------------------------
            # 6.6: Generate and stream the interviewer's response
            # --------------------------------------------------

            with st.chat_message("assistant"):

                # Send the complete conversation history to Claude
                # so that it can understand previous responses
                # and maintain the context of the interview.

                with claude.messages.stream(
                    model=str(st.session_state["claude"]),
                    max_tokens=MAX_TOKENS,
                    system=system_prompt,
                    messages=messages
                ) as stream:

                    # Display the response incrementally as Claude
                    # generates it.
                    #
                    # write_stream() also returns the complete
                    # response when the text stream finishes.
                    response = st.write_stream(stream.text_stream)

            # --------------------------------------------------
            # 6.7: Save the interviewer's response
            # --------------------------------------------------

            # Preserve the generated response so that it is
            # available during future conversations and evaluation.

            messages.append({
                "role": "assistant",
                "content": str(response)
            })

            # Increment the candidate response counter after
            # successfully generating the interviewer's response.
            st.session_state.user_message_count += 1

            # --------------------------------------------------
            # 6.8: Check interview completion
            # --------------------------------------------------

            # Mark the interview as complete when the candidate
            # reaches the maximum allowed number of responses.

            if (
                st.session_state.user_message_count
                >= MAX_USER_MESSAGES
            ):
                st.session_state.chat_complete = True


# ==============================================================
# SECTION 7: INTERVIEW COMPLETION
# ==============================================================

# Once the interview is complete, allow the candidate to
# request an evaluation of their performance.

if (
    st.session_state.chat_complete
    and not st.session_state.feedback_shown
):

    st.success("Your interview has been completed successfully.")

    st.button(
        "Get feedback",
        on_click=show_feedback
    )


# ==============================================================
# SECTION 8: INTERVIEW FEEDBACK AND EVALUATION
# ==============================================================

# Display the feedback screen when the candidate requests
# an evaluation of the completed interview.

if st.session_state.feedback_shown:

    st.subheader("Interview Feedback", divider="rainbow")

    # Generate feedback only once per interview.
    # Subsequent Streamlit reruns reuse the stored feedback.

    if st.session_state.feedback is None:

        # ------------------------------------------------------
        # 8.1: Prepare conversation history for evaluation
        # ------------------------------------------------------

        # Convert the conversation history into a single string
        # containing both candidate and interviewer messages.
        #
        # Example:
        # user: I have experience in Java.
        # assistant: Explain dependency injection.

        conversation_history = "\n".join(
            f"{msg['role']}: {msg['content']}"
            for msg in st.session_state.messages
        )

        # ------------------------------------------------------
        # 8.2: Initialize the feedback client
        # ------------------------------------------------------

        # Create a separate Anthropic client for evaluation.
        # This uses the same HAI Proxy and authentication details
        # as the interviewer client.

        feedback_client = Anthropic(
            base_url=BASE_URL,
            auth_token=API_KEY
        )

        # ------------------------------------------------------
        # 8.3: Define the evaluator's system prompt
        # ------------------------------------------------------

        # Unlike the interviewer, the evaluator is responsible
        # only for assessing the candidate's performance.

        feedback_system_prompt = """
            You are a helpful tool that provides feedback
            on an interviewee's performance.

            Before the feedback, give a score from 1 to 10.

            Follow this format:

            Overall Score: <Your score>/10

            Feedback: <Your detailed feedback>

            Give only the evaluation and feedback.
            Do not ask any additional questions.
            Do not engage in conversation.
        """

        # ------------------------------------------------------
        # 8.4: Generate interview feedback
        # ------------------------------------------------------

        # Send the entire interview conversation to Claude
        # for evaluation using a non-streaming API call.

        with st.spinner("Evaluating your interview performance..."):

            feedback_completion = feedback_client.messages.create(
                model=str(st.session_state["claude"]),
                max_tokens=MAX_TOKENS,
                system=feedback_system_prompt,
                messages=[
                    {
                        "role": "user",
                        "content": f"""
                            Evaluate the following interview:

                            {conversation_history}
                        """
                    }
                ]
            )

        # ------------------------------------------------------
        # 8.5: Extract and store generated feedback
        # ------------------------------------------------------

        # Anthropic responses may contain different content block
        # types. Extract only text blocks to avoid accessing
        # unsupported attributes on other block types.

        st.session_state.feedback = "\n".join(
            block.text
            for block in feedback_completion.content
            if block.type == "text"
        )

    # ----------------------------------------------------------
    # 8.6: Display interview feedback
    # ----------------------------------------------------------

    # Display the stored feedback on every rerun without making
    # another API request to Claude.

    st.markdown(st.session_state.feedback)

    # ----------------------------------------------------------
    # 8.7: Restart the interview
    # ----------------------------------------------------------

    # Reload the browser page to establish a new Streamlit
    # session and return the candidate to the setup screen.

    if st.button("Restart interview", type="primary"):

        streamlit_js_eval(
            js_expressions="parent.window.location.reload()"
        )
