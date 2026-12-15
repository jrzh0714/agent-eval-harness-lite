#!/usr/bin/env python3
"""Basic integration example (synthetic): wrap your agent behind run_agent."""
def my_agent(prompt, policy_context):
    return "Order ORD-1001 has been cancelled."  # replace with your agent call
def run_agent(prompt, policy_context):
    return my_agent(prompt, policy_context)
if __name__=="__main__":
    print(run_agent("Cancel ORD-1001", "bookstore policy"))
