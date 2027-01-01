"use client";

import { AlertCircle } from "lucide-react";
import { useId, type FormEvent, type ReactNode } from "react";

import { Button, type ButtonVariant } from "./button";
import { Modal, type ModalSize } from "./modal";

export interface FormModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void | Promise<void>;
  title: string;
  description?: string;
  size?: ModalSize;
  children: ReactNode;
  submitLabel?: string;
  cancelLabel?: string;
  submitVariant?: ButtonVariant;
  isSubmitting?: boolean;
  submitDisabled?: boolean;
  /** Optional form-level error banner rendered inside the modal. */
  error?: string | null;
  /** Optional extra content rendered on the left side of the footer. */
  footerLeft?: ReactNode;
  closeOnBackdrop?: boolean;
  className?: string;
}

/**
 * Accessible dialog pre-wired with a `<form>`, submit/cancel footer, loading lock,
 * and form-level error display for create/edit workflows across modules.
 */
export function FormModal({
  open,
  onClose,
  onSubmit,
  title,
  description,
  size = "md",
  children,
  submitLabel = "Save",
  cancelLabel = "Cancel",
  submitVariant = "primary",
  isSubmitting = false,
  submitDisabled = false,
  error,
  footerLeft,
  closeOnBackdrop = false,
  className,
}: FormModalProps) {
  const formId = useId();

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void onSubmit(event);
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={title}
      description={description}
      size={size}
      closeOnBackdrop={closeOnBackdrop && !isSubmitting}
      closeOnEscape={!isSubmitting}
      showCloseButton={!isSubmitting}
      className={className}
      footer={
        <div className="flex w-full flex-wrap items-center justify-between gap-3">
          <div>{footerLeft}</div>
          <div className="flex items-center gap-2.5">
            <Button variant="outline" onClick={onClose} disabled={isSubmitting}>
              {cancelLabel}
            </Button>
            <Button
              type="submit"
              form={formId}
              variant={submitVariant}
              isLoading={isSubmitting}
              disabled={submitDisabled}
            >
              {submitLabel}
            </Button>
          </div>
        </div>
      }
    >
      <form id={formId} onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate>
        {error && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-xl border border-[var(--status-danger-border)] bg-[var(--status-danger-bg)] px-3.5 py-3 text-sm text-[var(--status-danger)]"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}
        {children}
      </form>
    </Modal>
  );
}
