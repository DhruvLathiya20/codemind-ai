import { Component } from "react";
import { AlertCircle, RefreshCw } from "lucide-react";

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error) {
    return {
      hasError: true,
      message: error?.message || "Something went wrong in the UI.",
    };
  }

  componentDidCatch(error) {
    console.error("CodeMind UI Error:", error);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="stitch-canvas flex h-screen items-center justify-center p-6 text-white">
          <div className="stitch-surface max-w-md rounded-2xl p-6 text-center">
            <AlertCircle className="mx-auto mb-3 h-8 w-8 text-red-400" />
            <h2 className="text-base font-semibold">UI hit an unexpected error</h2>
            <p className="mt-1.5 text-xs text-[#9a9a9a]">{this.state.message}</p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="btn-press mt-4 inline-flex items-center gap-2 rounded-full bg-white px-4 py-2 text-xs font-semibold text-[#171717] hover:bg-[#e5e5e5]"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Reload App
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
