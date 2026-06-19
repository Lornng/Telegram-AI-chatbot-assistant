def add_file(context, file_path: str, file_name: str):
    if "files" not in context.user_data:
        context.user_data["files"] = []
    context.user_data["files"].append({"path": file_path, "name": file_name})


def get_files(context) -> list:
    return context.user_data.get("files", [])


def clear_session(context):
    context.user_data.clear()
