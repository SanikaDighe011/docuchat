import { Component } from "react";

export default class ErrorBoundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error) {
    console.error("The app crashed:", error);
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="auth-page">
        <div className="auth-card">
          <div className="logo">📄 DocuChat</div>
          <h1>Something went wrong</h1>
          <p className="muted">
            The page hit an unexpected problem. Reloading usually fixes it.
          </p>
          <button className="btn" onClick={() => window.location.reload()}>
            Reload the page
          </button>
        </div>
      </div>
    );
  }
}