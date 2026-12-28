"""Domain errors. Messages are Vietnamese because they are shown to HR users."""


class DomainError(Exception):
    status_code = 400
    code = "bad_request"
    message = "Yêu cầu không hợp lệ."

    def __init__(self, message: str | None = None, code: str | None = None) -> None:
        super().__init__(message or self.message)
        if message:
            self.message = message
        if code:
            self.code = code


class NotFound(DomainError):
    status_code = 404
    code = "not_found"
    message = "Không tìm thấy dữ liệu."


class Unauthorized(DomainError):
    status_code = 401
    code = "unauthorized"
    message = "Bạn cần đăng nhập."


class Forbidden(DomainError):
    status_code = 403
    code = "forbidden"
    message = "Bạn không có quyền thực hiện thao tác này."


class Conflict(DomainError):
    status_code = 409
    code = "conflict"
    message = "Dữ liệu bị trùng."


class InsufficientCredits(DomainError):
    status_code = 402
    code = "insufficient_credits"
    message = "Không đủ credit. Vui lòng nạp thêm."


class PayloadTooLarge(DomainError):
    status_code = 413
    code = "payload_too_large"
    message = "File quá lớn."


# Errors raised inside the pipeline. `file_fault` decides whether the CV is charged.
class PipelineError(Exception):
    def __init__(self, code: str, *, file_fault: bool, retryable: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.file_fault = file_fault
        self.retryable = retryable


# Vietnamese labels for pipeline error codes shown in the UI.
PIPELINE_ERROR_MESSAGES = {
    "unsupported_type": "Định dạng file không hỗ trợ.",
    "encrypted_pdf": "File PDF có mật khẩu.",
    "corrupt_file": "File bị hỏng, không đọc được.",
    "empty_text": "Không đọc được nội dung trong file.",
    "too_many_pages": "File quá nhiều trang (tối đa 20 trang).",
    "doc_unsupported": "File .doc (Word cũ) chưa hỗ trợ. Vui lòng lưu lại thành .docx hoặc PDF.",
    "ocr_unavailable": "Dịch vụ OCR đang lỗi, sẽ thử lại sau.",
    "llm_unavailable": "Dịch vụ AI đang lỗi, sẽ thử lại sau.",
    "llm_bad_output": "AI trả kết quả không hợp lệ.",
    "no_credit": "Hết credit khi đang xử lý.",
    "internal": "Lỗi hệ thống.",
}
